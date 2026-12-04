import { useState } from "react";
import { Button, Dropdown, Image, Modal, Table, Tag, Typography } from "antd";

const disclaimer = "展示级示意复刻，非测绘成果";

const sources = [
  {
    id: "S1",
    title: "官渡校区平面图（2020）",
    url: "https://www.gdupt.edu.cn/info/1026/23185.htm",
    use: "主拓扑来源：建筑相对位置、道路走向、水体",
    status: "已获取",
  },
  {
    id: "S2",
    title: "官渡校区导视图",
    url: "https://www.gdupt.edu.cn/info/1026/23186.htm",
    use: "校门与主要节点交叉核对",
    status: "已获取",
  },
  {
    id: "S3",
    title: "校园风光（官渡航拍/全景）",
    url: "https://www.gdupt.edu.cn/xxjj/xyfg1/4.htm",
    use: "体量与朝向辅助判读，20 张参考图",
    status: "已获取",
  },
  {
    id: "S4",
    title: "官渡校区 VR 全景",
    url: "https://www.720yun.com/vr/bb8jzOkksy7",
    use: "主要节点朝向参考（未批量抓取瓦片）",
    status: "部分获取",
  },
  {
    id: "S5",
    title: "南方+ 官渡校区航拍",
    url: "http://static.nfapp.southcn.com/content/202306/27/c7835577.html",
    use: "南门轴线与建筑高度辅助判读",
    status: "已获取",
  },
  {
    id: "S6",
    title: "2024 研考手绘地图",
    url: "https://www.gdupt.edu.cn/yjsb/info/1059/2505.htm",
    use: "建筑名称交叉核对",
    status: "已获取",
  },
  {
    id: "S7",
    title: "2022 新生手绘地图",
    url: "https://m.gengsan.com/gaokao/2338042.html",
    use: "建筑名称交叉核对",
    status: "访问被拒绝（HTTP 444）",
  },
  {
    id: "S8",
    title: "校区约 500 亩",
    url: "https://www.gdupt.edu.cn/zcjy/info/1028/2573.htm",
    use: "比例尺标定",
    status: "已获取",
  },
  {
    id: "S9",
    title: "官渡校区体育场地面积",
    url: "https://site.gdupt.edu.cn/tiyuxi/info/1055/3081.htm",
    use: "田径场 14,619㎡ 比例校验",
    status: "已获取",
  },
  {
    id: "S10",
    title: "图书馆约 2 万㎡",
    url: "https://lib.gdupt.edu.cn/bggk.htm",
    use: "图书馆体量交叉校验",
    status: "已获取",
  },
  {
    id: "S11",
    title: "电梯维保楼栋表",
    url: "https://www.gdupt.edu.cn/houqinbu/info/1073/5651.htm",
    use: "楼栋名称参考（PDF 附件未解析）",
    status: "部分获取",
  },
  {
    id: "S12",
    title: "高德地图官渡校区坐标",
    url: "https://ditu.amap.com/place/B029C02S98",
    use: "WGS84 锚点 21.679490, 110.922573",
    status: "已获取",
  },
];

export function ReplicaNotesButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="small" onClick={() => setOpen(true)} aria-label="复刻说明">
        复刻说明
      </Button>
      <Modal
        open={open}
        onCancel={() => setOpen(false)}
        footer={null}
        width={880}
        title="校园复刻说明"
        styles={{ body: { maxHeight: "68vh", overflow: "auto" } }}
      >
        <Typography.Paragraph>
          <Tag color="gold">展示级示意</Tag>
          <strong>{disclaimer}</strong>
          。建筑外廓由公开平面图逐点描图得到，比例尺以校区约 500
          亩标定，田径场面积 14,619㎡
          作为交叉校验；坐标不是测绘控制点，不能用于工程、导航或消防用途。
        </Typography.Paragraph>
        <Typography.Paragraph>
          <strong>分层说明：</strong>业务 6
          栋（图书馆、第一教学楼、学科实验楼、体育馆、第一食堂、
          学生宿舍一区）从后端 API
          读取名称、容量、状态、告警与设备，可点击、可导航；地标 8
          个（南门、第二教学楼、科技楼、科技会堂、综合办公楼、东湖、西湖、田径场）只做可辨识体块与标签；其余约
          25 个体块为背景层，无可交互业务数据。
        </Typography.Paragraph>
        <Typography.Paragraph style={{ marginTop: 16 }}>
          <strong>复刻前后对比</strong>
        </Typography.Paragraph>
        <div style={{ display: "flex", gap: 12 }}>
          <Image
            width={420}
            src="/campus/replica-before.png"
            alt="复刻前示意校园"
            fallback="data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='236'%3E%3Crect width='420' height='236' fill='%230d1d27'/%3E%3Ctext x='210' y='120' fill='%238fb6c4' font-size='14' text-anchor='middle'%3E复刻前截图未生成%3C/text%3E%3C/svg%3E"
          />
          <Image
            width={420}
            src="/campus/replica-after.png"
            alt="复刻后示意校园"
            fallback="data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='236'%3E%3Crect width='420' height='236' fill='%230d1d27'/%3E%3Ctext x='210' y='120' fill='%238fb6c4' font-size='14' text-anchor='middle'%3E复刻后截图未生成%3C/text%3E%3C/svg%3E"
          />
        </div>
        <Typography.Paragraph style={{ marginTop: 16 }}>
          <strong>数据来源</strong>
        </Typography.Paragraph>
        <Table
          size="small"
          rowKey="id"
          pagination={false}
          dataSource={sources}
          columns={[
            { title: "编号", dataIndex: "id", width: 64 },
            { title: "资料", dataIndex: "title" },
            {
              title: "链接",
              dataIndex: "url",
              render: (url: string) => (
                <a href={url} target="_blank" rel="noreferrer">
                  {url.replace(/^https?:\/\//, "").slice(0, 42)}
                </a>
              ),
            },
            { title: "用途", dataIndex: "use" },
            { title: "状态", dataIndex: "status", width: 120 },
          ]}
        />
      </Modal>
    </>
  );
}

const helpItems = [
  {
    key: "select",
    label: "怎么选建筑",
    body: "左侧搜索框输入建筑名称、分类或 ID 后回车，或在三维场景中单击建筑与标牌。选中后右侧面板显示档案；空白处单击取消选择。",
  },
  {
    key: "alert",
    label: "怎么看告警",
    body: "建筑顶部的彩色灯带与标牌颜色来自后端聚合状态：绿=正常、黄=预警、红=严重、灰=离线。安全页列出待处置告警，先确认再在风险解除后关闭。",
  },
  {
    key: "replica",
    label: "哪些是示意",
    body: `${disclaimer}。只有 6 栋业务建筑带真实业务数据；8 个地标只有名称与体块；其余体块是背景层，不能点击、不会告警。`,
  },
];

export function CampusHelp() {
  return (
    <Dropdown
      menu={{
        items: helpItems.map((item) => ({
          key: item.key,
          label: item.label,
        })),
        onClick: ({ key }) => {
          const item = helpItems.find((entry) => entry.key === key);
          if (item) Modal.info({ title: item.label, content: item.body });
        },
      }}
    >
      <Button size="small" aria-label="帮助">
        帮助
      </Button>
    </Dropdown>
  );
}
