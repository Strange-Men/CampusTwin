export const statusColors = {
  normal: "#4fd6b4",
  warning: "#ffbd62",
  critical: "#ff617b",
  offline: "#74849c",
};
export const statusLabels = {
  normal: "正常",
  warning: "预警",
  critical: "严重",
  offline: "离线",
};
export const routes = [
  { path: "/overview", title: "孪生总览", index: "01", stage: "M0" },
  { path: "/safety", title: "安全预警", index: "02", stage: "M1" },
  { path: "/energy", title: "能耗管理", index: "03", stage: "M2" },
  { path: "/devices", title: "设备运维", index: "04", stage: "M2" },
  { path: "/emergency", title: "应急推演", index: "05", stage: "M3" },
  { path: "/guide", title: "虚拟导览", index: "06", stage: "M4" },
];
