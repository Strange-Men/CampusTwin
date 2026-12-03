import { useEffect, useState } from "react";
import { Alert, Button, Form, Input, Modal, Space, Tag } from "antd";
import { ApiError, get, post } from "../api/client";
import { timedController } from "../api/timeout";
import { useActivity } from "../state/activity";
import { useAuth, validSession, type AdminSession } from "../state/auth";
import { formatTime } from "../time";

export function AdminAccess() {
  const { session, verified, setSession } = useAuth();
  const { suspended, revision } = useActivity();
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [form] = Form.useForm<{ username: string; password: string }>();
  const token = session?.token;
  useEffect(() => {
    if (!token || suspended) return;
    const { controller, finish } = timedController();
    get<{ role: "admin" | "visitor"; expires_at: string | null }>(
      "/auth/session",
      controller.signal,
    )
      .then((data) => {
        if (
          controller.signal.aborted ||
          useAuth.getState().session?.token !== token
        )
          return;
        if (
          data.role === "admin" &&
          data.expires_at &&
          Date.parse(data.expires_at) > Date.now()
        ) {
          useAuth.getState().verify(data.expires_at);
        } else setSession(null);
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted)
          setError(error instanceof Error ? error.message : String(error));
      })
      .finally(finish);
    return () => {
      controller.abort();
      finish();
    };
  }, [token, suspended, revision, setSession]);
  useEffect(() => {
    if (!session) return;
    const expire = () => {
      if (Date.parse(session.expires_at) <= Date.now()) {
        setSession(null);
        setError("管理员会话已到期，请重新登录");
      }
    };
    const timer = setTimeout(
      expire,
      Math.max(0, Date.parse(session.expires_at) - Date.now()),
    );
    document.addEventListener("visibilitychange", expire);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", expire);
    };
  }, [session, setSession]);
  const close = () => {
    if (!pending) {
      form.resetFields();
      setOpen(false);
      setError("");
    }
  };
  const login = async ({
    username,
    password,
  }: {
    username: string;
    password: string;
  }) => {
    setPending(true);
    setError("");
    try {
      const value = await post<AdminSession>("/auth/login", {
        username,
        password,
      });
      if (!validSession(value)) throw new Error("管理员会话响应无效");
      setSession(value, true);
      setOpen(false);
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error));
    } finally {
      form.resetFields(["password"]);
      setPending(false);
    }
  };
  const logout = async () => {
    setPending(true);
    setError("");
    try {
      await post("/auth/logout", {});
    } catch (error) {
      setError(
        error instanceof ApiError
          ? error.message + "；本地会话已清除，服务端撤销未完成"
          : "本地会话已清除，服务端撤销未完成",
      );
      setOpen(true);
    } finally {
      setSession(null);
      setPending(false);
    }
  };
  return (
    <>
      <Space size={6} className="admin-access">
        <Tag color={session && verified ? "cyan" : "default"}>
          {session && verified ? "演示管理员" : "访客只读"}
        </Tag>
        {session ? (
          <Button
            size="small"
            loading={pending}
            disabled={Boolean(suspended)}
            onClick={() => void logout()}
            title={"会话到期：" + formatTime(session.expires_at)}
          >
            退出管理员
          </Button>
        ) : (
          <Button
            size="small"
            disabled={Boolean(suspended)}
            onClick={() => {
              setError("");
              setOpen(true);
            }}
          >
            管理员登录
          </Button>
        )}
      </Space>
      <Modal
        title="演示管理员登录"
        open={open}
        onCancel={close}
        footer={null}
        destroyOnHidden
      >
        <Alert
          type="info"
          showIcon
          title="所有访客共享同一份模拟数据。管理员操作会影响其他访客；账号凭证仅由服务端配置。"
        />
        {error && <Alert type="error" showIcon title={error} />}
        <Form
          form={form}
          layout="vertical"
          onFinish={(values) => void login(values)}
          autoComplete="off"
          className="admin-login-form"
        >
          <Form.Item
            name="username"
            label="管理员账号"
            rules={[{ required: true, message: "请输入管理员账号" }]}
          >
            <Input
              aria-label="管理员账号"
              autoComplete="username"
              maxLength={80}
            />
          </Form.Item>
          <Form.Item
            name="password"
            label="管理员密码"
            rules={[{ required: true, message: "请输入管理员密码" }]}
          >
            <Input.Password
              aria-label="管理员密码"
              autoComplete="off"
              maxLength={256}
            />
          </Form.Item>
          <Button
            type="primary"
            htmlType="submit"
            loading={pending}
            disabled={Boolean(suspended)}
          >
            登录
          </Button>
        </Form>
      </Modal>
    </>
  );
}
