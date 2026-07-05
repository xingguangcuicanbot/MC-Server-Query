# 🐱 MC-Server-Query

Minecraft Java/基岩版服务器信息查询器

## ✨ 特性

- ✅ 支持 **Java版** 和 **基岩版** 服务器查询
- ✅ 图形界面 (GUI)，简单易用
- ✅ 纯 Python 标准库实现，**零依赖**
- ✅ 基于 socket 网络库，**不使用任何第三方API**
- ✅ 多线程查询，界面不卡顿
- ✅ 暗色主题界面

## 🚀 使用方法

### 环境要求

- Python 3.6+
- tkinter (通常随 Python 一起安装)

### 运行

```bash
python3 mc_server_query_gui.py
```

## 📖 原理说明

### Java版查询

1. TCP 连接到服务器
2. 发送握手包（包含协议版本、服务器地址、端口）
3. 发送状态请求包
4. 接收并解析 JSON 响应

### 基岩版查询

1. UDP 发送 Unconnected Ping 包（包含 MAGIC 签名）
2. 接收 Unconnected Pong 响应
3. 解析分号分隔的服务器信息

## 📸 截图

运行后会显示一个暗色主题的图形界面，输入服务器地址和端口后点击查询即可。

## 📝 注意事项

- Java版默认端口：25565
- 基岩版默认端口：19132
- 查询需要服务器在线且可访问

## 📜 License

MIT License

---

Made with 🐱 by 白子酱