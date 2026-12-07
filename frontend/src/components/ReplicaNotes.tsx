import { useState } from "react";
import { Button, Dropdown, Image, Modal, Table, Tag, Typography } from "antd";

const disclaimer = "展示级示意复刻，非测绘成果";

const sources = [
  {
    id: "S1",
    title: "官渡校区平面图（2020）",
    url: "https://www.gdupt.edu.cn/info/1026/23185.htm",
    use: "主拓扑：30 栋 footprint、道路、水体、校门",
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
    title: "校园风光（官渡航拍/全景/南门）",
    url: "https://www.gdupt.edu.cn/xxjj/xyfg1/4.htm",
    use: "全校区体量、朝向与南门轴线",
    status: "已获取",
  },
  {
    id: "S4",
    title: "官渡校区 720° VR 全景",
    url: "https://www.720yun.com/vr/bb8jzOkksy7",
    use: "主要节点朝向参考（未批量抓取画面）",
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
  {
    id: "S13",
    title: "图书馆印象（正面/中庭）",
    url: "https://lib.gdupt.edu.cn/xszl/index2fanye.html",
    use: "图书馆南侧主入口、台阶与幕墙",
    status: "已获取",
  },
  {
    id: "S14",
    title: "校园风光 p2（学科实验楼/第二教学楼）",
    url: "https://www.gdupt.edu.cn/xxjj/xyfg1/2.htm",
    use: "学科实验楼与第二教学楼正面",
    status: "已获取",
  },
  {
    id: "S15",
    title: "校园风光 p3（图书馆/第二教学楼）",
    url: "https://www.gdupt.edu.cn/xxjj/xyfg1/3.htm",
    use: "图书馆与第二教学楼第二视角",
    status: "已获取",
  },
  {
    id: "S16",
    title: "校园风光 p4（第一教学楼/南门）",
    url: "https://www.gdupt.edu.cn/xxjj/xyfg1/4.htm",
    use: "第一教学楼夜景投影与南门正面",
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
        width={920}
        title="校园复刻说明 · M8 精细体量与入口级路网"
        styles={{ body: { maxHeight: "68vh", overflow: "auto" } }}
      >
        <Typography.Paragraph>
          <Tag color="gold">展示级示意</Tag>
          <strong>{disclaimer}</strong>
          。30 栋建筑外廓由 2020
          官方平面图逐点描图，并用航拍、官网照片和校门位置交叉校正；比例尺以校区约
          500 亩标定，田径场面积 14,619㎡
          作为交叉校验；坐标不是测绘控制点，不能用于工程、测量或消防用途。
        </Typography.Paragraph>
        <Typography.Paragraph>
          <strong>分层说明：</strong>业务 6
          栋（图书馆、第一教学楼、学科实验楼、体育馆、第一食堂、学生宿舍一区）从后端
          API 读取名称、容量、状态、告警与设备，可点击、可告警、可导航，为最高
          Detail；建筑地标 8
          栋（第二教学楼、科技楼、科技会堂、综合办公楼、中专楼、计算机学院楼、第二食堂、学生宿舍二区）为
          LOD2，带入口、雨棚、屋顶形态和可读名称；背景 16 栋为
          LOD1.5，有准确体量、层带和窗带，不可选、无业务数据；南门、东湖、西湖、田径场
          4 个场景地标单独增强，不占 30 栋建筑的 LOD 配额。
        </Typography.Paragraph>
        <Typography.Paragraph>
          <strong>入口级路网：</strong>以校园道路中心线为骨架，30
          栋建筑全部有入口标记。6 栋业务楼保持
          nav-library、nav-teaching、nav-lab、nav-sports、nav-canteen、nav-dorm
          稳定 ID；其余 24 栋为 ent-{"{building_id}"}
          ，只参与图连通和前端展示，不是业务对象，也不会出现在告警、能耗或导览站点中。导航以
          <code> /api/v1/navigation </code>
          为唯一来源；前端布局不再保存导航数组。构建脚本逐边校验，可通行边不穿过
          30 栋 footprint、东湖或西湖。D05 默认起点 nav-grid-1-0、3 个集合点和 6
          条历史边 ID 保持不变。
        </Typography.Paragraph>
        <Typography.Paragraph>
          <strong>参考来源：</strong>M8 参考矩阵登记 77 条公开来源，30/30
          栋至少有 1 个航拍、全景或街景来源；14 栋重点建筑至少有 2
          个独立来源；16 栋背景建筑没有单栋正面照时，用航拍裁切、2020
          平面图和同类型立面推断，置信度标 C。仓库只保存
          URL、标题、视角、等级和版权备注，不打包原图，也不把无源转发图作为验收依据。
        </Typography.Paragraph>
        <Typography.Paragraph style={{ marginTop: 16 }}>
          <strong>复刻前后对比</strong>
        </Typography.Paragraph>
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <Image
            width={420}
            src="/campus/replica-before.png"
            alt="复刻前示意校园"
            fallback="data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='236'%3E%3Crect width='420' height='236' fill='%230d1d27'/%3E%3Ctext x='210' y='120' fill='%238fb6c4' font-size='14' text-anchor='middle'%3E复刻前截图未生成%3C/text%3E%3C/svg%3E"
          />
          <Image
            width={420}
            src="/campus/m8-overview.png"
            alt="M8 精细校园全景"
            fallback="data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='236'%3E%3Crect width='420' height='236' fill='%230d1d27'/%3E%3Ctext x='210' y='120' fill='%238fb6c4' font-size='14' text-anchor='middle'%3EM8 截图待生成%3C/text%3E%3C/svg%3E"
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
            { title: "状态", dataIndex: "status", width: 110 },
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
    body: "左侧搜索框输入建筑名称、分类或 ID 后回车，或在三维场景中单击业务建筑与标牌。选中后右侧面板显示档案；空白处单击取消选择。背景建筑与场景地标不进入业务查询。",
  },
  {
    key: "alert",
    label: "怎么看告警",
    body: "建筑顶部的彩色灯带与标牌颜色来自后端聚合状态：绿=正常、黄=预警、红=严重、灰=离线。安全页列出待处置告警，先确认再在风险解除后关闭。",
  },
  {
    key: "replica",
    label: "哪些是示意",
    body: `${disclaimer}。只有 6 栋业务建筑带真实业务数据；8 栋建筑地标是 LOD2 静态体量；16 栋背景是 LOD1.5 体量；南门、东湖、西湖、田径场是场景地标。30 栋都有入口标记，但静态建筑入口不参与火灾推演起点。`,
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
