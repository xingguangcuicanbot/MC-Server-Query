#!/usr/bin/env python3
"""
Minecraft Java/基岩版服务器信息查询器 (GUI版)
不依赖第三方API，基于socket网络库实现
作者：白子酱喵～
"""

import socket
import struct
import json
import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading


class VarInt:
    """VarInt 编解码器（Minecraft协议专用）"""

    @staticmethod
    def encode(value):
        result = b''
        while True:
            byte = value & 0x7F
            value >>= 7
            if value != 0:
                byte |= 0x80
            result += bytes([byte])
            if value == 0:
                break
        return result

    @staticmethod
    def decode(data, offset=0):
        result = 0
        shift = 0
        while True:
            if offset >= len(data):
                raise ValueError("VarInt 数据不完整")
            byte = data[offset]
            result |= (byte & 0x7F) << shift
            offset += 1
            if (byte & 0x80) == 0:
                break
            shift += 7
        return result, offset


class MinecraftQuery:
    """Minecraft Java版服务器查询器"""

    PROTOCOL_VERSION = 767

    def __init__(self, host, port=25565, timeout=5):
        self.host = host
        self.port = port
        self.timeout = timeout

    def _build_handshake_packet(self):
        packet_id = VarInt.encode(0x00)
        protocol = VarInt.encode(self.PROTOCOL_VERSION)
        server_addr = VarInt.encode(len(self.host)) + self.host.encode('utf-8')
        server_port = struct.pack('>H', self.port)
        next_state = VarInt.encode(1)
        data = packet_id + protocol + server_addr + server_port + next_state
        return VarInt.encode(len(data)) + data

    def _build_status_request_packet(self):
        packet_id = VarInt.encode(0x00)
        return VarInt.encode(len(packet_id)) + packet_id

    def _receive_packet(self, sock):
        length, offset = self._read_varint_from_socket(sock)
        data = b''
        while len(data) < length:
            chunk = sock.recv(length - len(data))
            if not chunk:
                raise ConnectionError("连接断开")
            data += chunk
        packet_id, _ = VarInt.decode(data, 0)
        return packet_id, data

    def _read_varint_from_socket(self, sock):
        result = 0
        shift = 0
        bytes_read = 0
        while True:
            byte_data = sock.recv(1)
            if not byte_data:
                raise ConnectionError("连接断开")
            byte = byte_data[0]
            result |= (byte & 0x7F) << shift
            bytes_read += 1
            if (byte & 0x80) == 0:
                break
            shift += 7
            if bytes_read > 5:
                raise ValueError("VarInt 过长")
        return result, bytes_read

    def query(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect((self.host, self.port))
            sock.sendall(self._build_handshake_packet())
            sock.sendall(self._build_status_request_packet())
            packet_id, data = self._receive_packet(sock)
            if packet_id != 0x00:
                raise ValueError(f"收到异常响应包ID: {packet_id}")
            _, json_start = VarInt.decode(data, 0)
            str_len, json_start = VarInt.decode(data, json_start)
            json_str = data[json_start:json_start + str_len].decode('utf-8')
            return json.loads(json_str)
        finally:
            sock.close()


class BedrockQuery:
    """Minecraft 基岩版服务器查询器"""

    MAGIC = b'\x00\xff\xff\x00\xfe\xfe\xfe\xfe\xfd\xfd\xfd\xfd\x12\x34\x56\x78'

    def __init__(self, host, port=19132, timeout=5):
        self.host = host
        self.port = port
        self.timeout = timeout

    def _build_unconnected_ping(self):
        packet_type = struct.pack('>B', 0x01)
        timestamp = struct.pack('>Q', int(time.time() * 1000))
        guid = struct.pack('>q', 0)
        return packet_type + timestamp + self.MAGIC + guid

    def query(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(self.timeout)
        try:
            sock.sendto(self._build_unconnected_ping(), (self.host, self.port))
            response_data, addr = sock.recvfrom(4096)
            packet_type = response_data[0]
            if packet_type != 0x1C:
                raise ValueError(f"收到异常响应包类型: {packet_type}")
            offset = 1 + 8 + 16
            offset += 8
            str_len = struct.unpack('>H', response_data[offset:offset + 2])[0]
            offset += 2
            server_info_str = response_data[offset:offset + str_len].decode('utf-8')
            parts = server_info_str.split(';')
            return {
                'edition': parts[0] if len(parts) > 0 else '',
                'motd': parts[1] if len(parts) > 1 else '',
                'protocol_version': parts[2] if len(parts) > 2 else '',
                'game_version': parts[3] if len(parts) > 3 else '',
                'online_players': parts[4] if len(parts) > 4 else '',
                'max_players': parts[5] if len(parts) > 5 else '',
                'server_id': parts[6] if len(parts) > 6 else '',
                'sub_motd': parts[7] if len(parts) > 7 else '',
                'game_mode': parts[8] if len(parts) > 8 else '',
                'port': parts[9] if len(parts) > 9 else '',
                'ip_port': parts[10] if len(parts) > 10 else '',
            }
        finally:
            sock.close()


class MinecraftQueryApp:
    """GUI 主应用"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Minecraft 服务器信息查询器 - 白子酱喵～ 🐱")
        self.root.geometry("600x550")
        self.root.resizable(False, False)

        self.bg_color = "#1e1e2e"
        self.fg_color = "#cdd6f4"
        self.accent_color = "#89b4fa"
        self.button_color = "#45475a"

        self.root.configure(bg=self.bg_color)
        self._create_widgets()

    def _create_widgets(self):
        title_frame = tk.Frame(self.root, bg=self.bg_color)
        title_frame.pack(pady=10)

        tk.Label(title_frame, text="🐱 Minecraft 服务器查询器", font=("微软雅黑", 18, "bold"), fg=self.accent_color, bg=self.bg_color).pack()
        tk.Label(title_frame, text="支持 Java版 & 基岩版 | 纯socket实现 | by 白子酱", font=("微软雅黑", 9), fg="#6c7086", bg=self.bg_color).pack()

        input_frame = tk.LabelFrame(self.root, text=" 服务器信息 ", font=("微软雅黑", 10, "bold"), fg=self.fg_color, bg=self.bg_color, bd=1, relief=tk.GROOVE)
        input_frame.pack(padx=15, pady=5, fill=tk.X)

        type_frame = tk.Frame(input_frame, bg=self.bg_color)
        type_frame.pack(pady=5, padx=10, fill=tk.X)
        tk.Label(type_frame, text="服务器类型:", font=("微软雅黑", 10), fg=self.fg_color, bg=self.bg_color).pack(side=tk.LEFT)
        self.server_type = ttk.Combobox(type_frame, values=["Java版", "基岩版"], width=10, state="readonly")
        self.server_type.set("Java版")
        self.server_type.pack(side=tk.LEFT, padx=10)

        addr_frame = tk.Frame(input_frame, bg=self.bg_color)
        addr_frame.pack(pady=5, padx=10, fill=tk.X)
        tk.Label(addr_frame, text="服务器地址:", font=("微软雅黑", 10), fg=self.fg_color, bg=self.bg_color).pack(side=tk.LEFT)
        self.host_entry = tk.Entry(addr_frame, font=("Consolas", 11), width=25)
        self.host_entry.insert(0, "localhost")
        self.host_entry.pack(side=tk.LEFT, padx=10)
        tk.Label(addr_frame, text="端口:", font=("微软雅黑", 10), fg=self.fg_color, bg=self.bg_color).pack(side=tk.LEFT)
        self.port_entry = tk.Entry(addr_frame, font=("Consolas", 11), width=8)
        self.port_entry.insert(0, "25565")
        self.port_entry.pack(side=tk.LEFT, padx=5)

        self.server_type.bind("<<ComboboxSelected>>", self._on_type_change)

        btn_frame = tk.Frame(self.root, bg=self.bg_color)
        btn_frame.pack(pady=10)
        self.query_btn = tk.Button(btn_frame, text="🔍 开始查询", font=("微软雅黑", 12, "bold"), fg="white", bg=self.accent_color, activebackground="#74c7ec", cursor="hand2", width=20, command=self._do_query)
        self.query_btn.pack()

        result_frame = tk.LabelFrame(self.root, text=" 查询结果 ", font=("微软雅黑", 10, "bold"), fg=self.fg_color, bg=self.bg_color, bd=1, relief=tk.GROOVE)
        result_frame.pack(padx=15, pady=5, fill=tk.BOTH, expand=True)

        self.result_text = scrolledtext.ScrolledText(result_frame, font=("Consolas", 10), bg="#181825", fg="#cdd6f4", insertbackground="#cdd6f4", wrap=tk.WORD, height=12)
        self.result_text.pack(padx=5, pady=5, fill=tk.BOTH, expand=True)

        self.status_var = tk.StringVar()
        self.status_var.set("就绪喵～ 输入服务器地址后点击查询")
        status_bar = tk.Label(self.root, textvariable=self.status_var, font=("微软雅黑", 9), fg="#6c7086", bg=self.bg_color, anchor=tk.W)
        status_bar.pack(padx=15, pady=(0, 5), fill=tk.X)

    def _on_type_change(self, event):
        if self.server_type.get() == "基岩版":
            self.port_entry.delete(0, tk.END)
            self.port_entry.insert(0, "19132")
        else:
            self.port_entry.delete(0, tk.END)
            self.port_entry.insert(0, "25565")

    def _do_query(self):
        host = self.host_entry.get().strip()
        port_str = self.port_entry.get().strip()
        if not host:
            messagebox.showwarning("提示", "请输入服务器地址喵！")
            return
        try:
            port = int(port_str)
        except ValueError:
            messagebox.showwarning("提示", "端口号必须是数字喵！")
            return

        self.query_btn.config(state=tk.DISABLED, text="⏳ 查询中...")
        self.result_text.delete(1.0, tk.END)
        self.status_var.set(f"正在连接 {host}:{port} ...")

        def query_thread():
            try:
                is_bedrock = self.server_type.get() == "基岩版"
                if is_bedrock:
                    query = BedrockQuery(host, port)
                    info = query.query()
                    formatted = self._format_bedrock(info)
                else:
                    query = MinecraftQuery(host, port)
                    info = query.query()
                    formatted = self._format_java(info)
                self.root.after(0, lambda: self._show_result(formatted, info))
            except Exception as e:
                self.root.after(0, lambda: self._show_error(str(e)))

        threading.Thread(target=query_thread, daemon=True).start()

    def _show_result(self, formatted, info):
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, formatted)
        self.status_var.set("查询成功喵！ ✅")
        self.query_btn.config(state=tk.NORMAL, text="🔍 开始查询")

    def _show_error(self, error):
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, f"❌ 查询失败喵！\n\n错误信息:\n{error}")
        self.status_var.set(f"查询失败: {error}")
        self.query_btn.config(state=tk.NORMAL, text="🔍 开始查询")

    def _format_java(self, info):
        lines = []
        lines.append("╔══════════════════════════════════════════╗")
        lines.append("║     Java版 服务器信息查询结果           ║")
        lines.append("╚══════════════════════════════════════════╝")
        lines.append("")
        if 'description' in info:
            desc = info['description']
            if isinstance(desc, dict):
                motd = desc.get('text', '') or desc.get('translate', '')
                if 'extra' in desc:
                    for extra in desc['extra']:
                        motd += extra.get('text', '')
            else:
                motd = str(desc)
            lines.append(f"📌 MOTD: {motd}")
        if 'version' in info:
            v = info['version']
            lines.append(f"🎮 游戏版本: {v.get('name', '未知')}")
            lines.append(f"📡 协议版本: {v.get('protocol', '未知')}")
        if 'players' in info:
            p = info['players']
            lines.append(f"👥 在线人数: {p.get('online', 0)} / {p.get('max', 0)}")
            if 'sample' in p and p['sample']:
                lines.append("   在线玩家列表:")
                for player in p['sample']:
                    lines.append(f"   • {player.get('name', '未知')}")
        if 'favicon' in info:
            lines.append("🖼️ 服务器图标: 有")
        if 'enforcesSecureChat' in info:
            lines.append(f"🔒 安全聊天: {'是' if info['enforcesSecureChat'] else '否'}")
        lines.append("")
        lines.append("═" * 44)
        return '\n'.join(lines)

    def _format_bedrock(self, info):
        lines = []
        lines.append("╔══════════════════════════════════════════╗")
        lines.append("║    基岩版 服务器信息查询结果            ║")
        lines.append("╚══════════════════════════════════════════╝")
        lines.append("")
        lines.append(f"📌 版本类型: {info.get('edition', '未知')}")
        lines.append(f"💬 MOTD: {info.get('motd', '未知')}")
        lines.append(f"🎮 游戏版本: {info.get('game_version', '未知')}")
        lines.append(f"📡 协议版本: {info.get('protocol_version', '未知')}")
        lines.append(f"👥 在线人数: {info.get('online_players', '0')} / {info.get('max_players', '0')}")
        lines.append(f"🎯 游戏模式: {info.get('game_mode', '未知')}")
        lines.append(f"📝 子MOTD: {info.get('sub_motd', '无')}")
        lines.append("")
        lines.append("═" * 44)
        return '\n'.join(lines)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = MinecraftQueryApp()
    app.run()
