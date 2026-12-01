# -*- coding: utf-8 -*-
"""gui.py — F75 灯光检测工具的图形界面（tkinter）。"""
import os, sys, json, csv, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import f75proto
import f75_tool

try:
    import tkinter as tk
    from tkinter import ttk, colorchooser, messagebox
except Exception as e:
    tk = None
    TK_ERROR = e

FONT = ('Microsoft YaHei UI', 10)


class App:
    def __init__(self, root):
        self.root = root
        self.sess = f75_tool.Session(log=self.log)
        self.scan_rows = {}
        self.n_leds = 96
        self.mode_choice = tk.StringVar(value='8')
        self.bright = tk.IntVar(value=5)
        self.speed = tk.IntVar(value=2)
        self.color = '#ffffff'
        self.addr = tk.IntVar(value=0)
        self.realtime = tk.BooleanVar(value=True)
        self.persist = tk.BooleanVar(value=False)
        self.direct = None
        root.title('F75 Atelier · 灯光检测工具（R1）')
        root.geometry('1080x720')
        root.configure(bg='#eef1ec')
        self.style = ttk.Style()
        try:
            self.style.theme_use('vista')
        except Exception:
            pass
        self.style.configure('TLabel', font=FONT)
        self.style.configure('TButton', font=FONT, padding=5)
        self.style.configure('TNotebook.Tab', font=FONT, padding=(12, 6))
        self.build()

    # ---------------------------------------------------------------- 界面
    def build(self):
        top = ttk.Frame(self.root, padding=(12, 10))
        top.pack(fill='x')
        ttk.Label(top, text='AULA F75 灯光检测', font=('Microsoft YaHei UI', 14, 'bold')).pack(side='left')
        self.status = ttk.Label(top, text='未连接', foreground='#8a5a00')
        self.status.pack(side='left', padx=16)
        ttk.Button(top, text='连接键盘', command=self.connect).pack(side='right', padx=4)
        ttk.Button(top, text='断开', command=self.disconnect).pack(side='right', padx=4)

        nb = ttk.Notebook(self.root)
        nb.pack(fill='both', expand=True, padx=12, pady=(0, 8))
        self.tab_state = ttk.Frame(nb, padding=10)
        self.tab_global = ttk.Frame(nb, padding=10)
        self.tab_scan = ttk.Frame(nb, padding=10)
        self.tab_backup = ttk.Frame(nb, padding=10)
        nb.add(self.tab_state, text='① 状态与备份')
        nb.add(self.tab_global, text='② 全局灯光测试')
        nb.add(self.tab_scan, text='③ 单灯地址扫描')
        nb.add(self.tab_backup, text='④ 恢复与说明')
        self.build_state()
        self.build_global()
        self.build_scan()
        self.build_backup()

        box = ttk.Frame(self.root, padding=(12, 0, 12, 8))
        box.pack(fill='both')
        ttk.Label(box, text='通信日志').pack(anchor='w')
        self.logtext = tk.Text(box, height=8, font=('Consolas', 9), bg='#1e2420', fg='#d8e6dc')
        self.logtext.pack(fill='both', expand=True)

    def build_state(self):
        f = self.tab_state
        ttk.Button(f, text='读取当前状态', command=self.refresh_state).pack(anchor='w')
        self.state_text = tk.Text(f, height=20, font=('Consolas', 10), bg='#fbfcf9')
        self.state_text.pack(fill='both', expand=True, pady=8)
        ttk.Button(f, text='备份当前灯光（写入 backup 文件夹）', command=self.do_backup).pack(anchor='w')

    def build_global(self):
        f = self.tab_global
        row = ttk.Frame(f); row.pack(anchor='w', pady=4)
        ttk.Label(row, text='灯效模式').pack(side='left')
        self.mode_box = ttk.Combobox(row, width=26, state='readonly',
                                     values=['%d %s' % (m[0], m[1]) for m in f75proto.MODES])
        self.mode_box.current(8)
        self.mode_box.pack(side='left', padx=8)
        row2 = ttk.Frame(f); row2.pack(anchor='w', pady=4)
        ttk.Label(row2, text='亮度 0-9').pack(side='left')
        ttk.Scale(row2, from_=0, to=9, variable=self.bright, length=220).pack(side='left', padx=8)
        row3 = ttk.Frame(f); row3.pack(anchor='w', pady=4)
        ttk.Label(row3, text='速度 0-4').pack(side='left')
        ttk.Scale(row3, from_=0, to=4, variable=self.speed, length=220).pack(side='left', padx=8)
        row4 = ttk.Frame(f); row4.pack(anchor='w', pady=4)
        self.swatch = tk.Label(row4, text='      ', bg='#ffffff', relief='solid')
        self.swatch.pack(side='left')
        ttk.Button(row4, text='选择颜色（写入当前模式 1 号色位）', command=self.pick_color).pack(side='left', padx=8)
        row5 = ttk.Frame(f); row5.pack(anchor='w', pady=8)
        ttk.Button(row5, text='应用模式/亮度/速度', command=self.apply_mode).pack(side='left')
        ttk.Button(row5, text='应用颜色', command=self.apply_color).pack(side='left', padx=8)
        ttk.Button(row5, text='读回验证', command=self.refresh_state).pack(side='left')
        ttk.Label(f, text='说明：每次写入后自动读回比对；有线与 2.4G 使用同一套灯光块结构。',
                  foreground='#5a6a60').pack(anchor='w', pady=(12, 0))

    def build_scan(self):
        f = self.tab_scan
        head = ttk.Frame(f); head.pack(fill='x')
        ttk.Label(head, text='单灯地址').pack(side='left')
        self.spin = ttk.Spinbox(head, from_=0, to=200, width=6, textvariable=self.addr)
        self.spin.pack(side='left', padx=6)
        ttk.Button(head, text='◀ 上一个', command=lambda: self.step(-1)).pack(side='left')
        ttk.Button(head, text='下一个 ▶', command=lambda: self.step(1)).pack(side='left', padx=4)
        ttk.Checkbutton(head, text='使用实时通道（不写闪存）', variable=self.realtime).pack(side='left', padx=10)
        ttk.Checkbutton(head, text='持久写入配色表（会写闪存）', variable=self.persist).pack(side='left')
        self.keyname = ttk.Label(head, text='', foreground='#2f6f4f')
        self.keyname.pack(side='left', padx=8)

        act = ttk.Frame(f); act.pack(fill='x', pady=6)
        ttk.Button(act, text='点亮此地址（白色）', command=lambda: self.light(self.addr.get())).pack(side='left')
        ttk.Button(act, text='全部熄灭', command=self.clear_leds).pack(side='left', padx=6)
        ttk.Button(act, text='整板扫描预备（进入自定义模式）', command=self.prepare_scan).pack(side='left', padx=6)

        res = ttk.Frame(f); res.pack(fill='x', pady=6)
        ttk.Button(res, text='✔ 这个地址亮了（记录）', command=lambda: self.mark('yes')).pack(side='left')
        ttk.Button(res, text='✘ 没有任何变化', command=lambda: self.mark('no')).pack(side='left', padx=6)
        ttk.Button(res, text='? 不确定/多灯同亮', command=lambda: self.mark('maybe')).pack(side='left')
        ttk.Button(res, text='导出扫描结果 CSV', command=self.export_scan).pack(side='left', padx=10)

        self.scan_text = tk.Text(f, height=16, font=('Consolas', 10), bg='#fbfcf9')
        self.scan_text.pack(fill='both', expand=True, pady=8)
        ttk.Label(f, text='建议顺序：Esc(0) → F1(12) → F2(18) …；未映射地址 6、84、90 以上用于寻找竖条灯/指示灯。',
                  foreground='#5a6a60').pack(anchor='w')

    def build_backup(self):
        f = self.tab_backup
        ttk.Button(f, text='列出备份文件', command=self.list_backups).pack(anchor='w')
        self.backup_list = tk.Listbox(f, height=8, font=('Consolas', 9))
        self.backup_list.pack(fill='x', pady=6)
        ttk.Button(f, text='恢复选中备份', command=self.do_restore).pack(anchor='w')
        txt = ('安全说明\n'
               '1. 每次会话开始都会自动备份当前灯光到 backup\\。\n'
               '2. 单灯扫描优先使用实时通道（0x88），不写板载闪存；实时通道不可用时才写配色块。\n'
               '3. 只使用已在 2.4G 通道验证过的写入命令（0x04 灯光块 / 0x09 调色板 / 0x02 配色块）。\n'
               '4. 有线通道目前只启用全局灯光读写（0x04 / 0x0a），单键配色块未验证，工具会拒绝写入。\n'
               '5. 不刷固件、不改按键映射、不写未知命令。')
        tk.Message(f, text=txt, width=820, font=FONT, justify='left').pack(anchor='w', pady=12)

    # ---------------------------------------------------------------- 动作
    def log(self, msg):
        line = datetime.datetime.now().strftime('%H:%M:%S ') + str(msg) + '\n'
        if hasattr(self, 'logtext'):
            self.logtext.insert('end', line)
            self.logtext.see('end')

    def connect(self):
        try:
            link = self.sess.connect()
            if link.kind == 'wired':
                self.direct = f75proto.DirectEngine(link)
                self.direct.start()
            self.status.config(text='已连接 · ' + link.kind_name, foreground='#1d6b45')
            self.log('连接成功: ' + link.kind_name)
            self.refresh_state()
            try:
                self.sess.save_backup('session-start')
            except Exception as e:
                self.log('自动备份失败: %s' % e)
        except Exception as e:
            self.status.config(text='连接失败', foreground='#a33')
            messagebox.showerror('连接失败', str(e))

    def disconnect(self):
        if self.direct:
            self.direct.stop()
            self.direct = None
        self.sess.close()
        self.status.config(text='未连接', foreground='#8a5a00')
        self.log('已断开')

    def refresh_state(self):
        if not self.sess.link:
            return
        try:
            led = self.sess.read_led()
            dec = f75proto.decode_led_block(led)
            pal = self.sess.read_palette()
            lines = ['连接方式: ' + self.sess.link.kind_name,
                     '灯光块: %d 字节, 魔数 %s' % (len(led), '正常' if dec['magic_ok'] else '异常'),
                     '当前模式: %d %s' % (dec['mode_raw'], dec['mode_name']),
                     '自定义标志: %d   休眠: %s 秒' % (dec['custom_flag'], dec['sleep_seconds']),
                     '', '各灯效槽位（亮度 / 速度 / 色号）:']
            for s in dec['slots']:
                lines.append('  模式%2d %-8s %d / %d / %d' % (s['mode'], s['name'], s['brightness'], s['speed'], s['color_index']))
            pd = f75proto.decode_palette(pal)
            lines += ['', '模式 1 调色板: ' + ' '.join(pd.get(1, {}).get('colors', []))]
            lines += ['', '原始灯光块十六进制:', f75proto.hexs(led)]
            self.state_text.delete('1.0', 'end')
            self.state_text.insert('1.0', '\n'.join(lines))
        except Exception as e:
            self.log('读取失败: %s' % e)

    def do_backup(self):
        try:
            self.sess.save_backup('manual')
        except Exception as e:
            messagebox.showerror('备份失败', str(e))

    def pick_color(self):
        c = colorchooser.askcolor(color=self.color)[1]
        if c:
            self.color = c
            self.swatch.config(bg=c)

    def apply_mode(self):
        if not self.sess.link:
            return
        try:
            led = bytearray(self.sess.read_led())
            mode = int(self.mode_box.get().split()[0])
            led[f75proto.OFF_MODE] = mode
            if mode == f75proto.CUSTOM_MODE:
                led[f75proto.OFF_CUSTOM] = 1
            slot = None
            for m, name, s, spd, col, multi in f75proto.MODES:
                if m == mode:
                    slot = s
            if slot is not None and slot >= 0:
                o = f75proto.SLOT_BASE + slot * 2
                led[o] = self.bright.get()
                led[o + 1] = ((self.speed.get() & 0x0F) << 4) | (led[o + 1] & 0x0F)
            self.sess.write_led(led)
            back = self.sess.read_led()
            ok = back[f75proto.OFF_MODE] == mode
            self.log('模式写入 %d -> 读回 %d %s' % (mode, back[f75proto.OFF_MODE], '一致' if ok else '不一致'))
            self.refresh_state()
        except Exception as e:
            messagebox.showerror('写入失败', str(e))

    def apply_color(self):
        if not self.sess.link:
            return
        try:
            mode = int(self.mode_box.get().split()[0])
            slot = None
            for m, name, s, spd, col, multi in f75proto.MODES:
                if m == mode:
                    slot = s
            if slot is None or slot < 0:
                raise OSError('该模式没有独立调色板')
            pal = bytearray(self.sess.read_palette())
            base = (slot + 1) * f75proto.PAL_BASE
            rgb = [int(self.color[i:i + 2], 16) for i in (1, 3, 5)]
            pal[base:base + 3] = bytes(rgb)
            self.sess.write_palette(pal)
            back = self.sess.read_palette()
            self.log('调色板写入 %s -> 读回 %s' % (self.color, '#%02x%02x%02x' % tuple(back[base:base + 3])))
            self.refresh_state()
        except Exception as e:
            messagebox.showerror('写入失败', str(e))

    # ---------------- 扫描
    def prepare_scan(self):
        if not self.sess.link:
            return
        try:
            c = self.sess.link.read_colors()
            self.n_leds = f75proto.led_count(c)
            self.log('配色块 %d 字节 => 灯位数 N=%d' % (len(c), self.n_leds))
            self.spin.config(to=max(200, self.n_leds + 16))
            led = bytearray(self.sess.read_led())
            led[f75proto.OFF_MODE] = f75proto.CUSTOM_MODE
            led[f75proto.OFF_CUSTOM] = 1
            self.sess.write_led(led)
            self.log('已切换到自定义模式（模式 21），准备单灯扫描')
        except Exception as e:
            messagebox.showerror('预备失败', str(e))

    def light(self, addr):
        if not self.sess.link:
            return
        self.keyname.config(text='LED %d (%s)' % (addr, f75proto.LED_TO_KEY.get(addr, '未映射')))
        try:
            if self.sess.link.kind == 'wired' and self.direct and not self.persist.get():
                self.direct.set_only(addr, (255, 255, 255))
                self.log('直推点亮 LED %d（不写闪存）' % addr)
                return
            if self.persist.get():
                n = f75proto.COLORS_N
                body = bytearray(n * 3)
                if 0 <= addr < n:
                    body[addr] = 255
                    body[n + addr] = 255
                    body[2 * n + addr] = 255
                self.sess.link.write_colors(body)
                self.log('配色表写入点亮 LED %d（已写闪存）' % addr)
                return
            if self.realtime.get() and self.sess.link.kind == 'dongle':
                self.sess.link.realtime(1, bytes([255, 255, 255, 1, addr]))
                self.log('实时点亮 LED %d' % addr)
            else:
                if self.sess.link.kind != 'dongle':
                    raise OSError('有线通道的单键配色未验证，已停止写入')
                c = bytearray(self.sess.read_colors())
                n = int(len(c) / 3)
                body = bytearray(len(c))
                if addr < n:
                    body[addr] = 255
                    body[n + addr] = 255
                    body[2 * n + addr] = 255
                self.sess.write_colors(body)
                self.log('写入配色块点亮 LED %d' % addr)
        except Exception as e:
            self.log('点亮失败: %s' % e)

    def clear_leds(self):
        try:
            if self.direct:
                self.direct.all_off()
                self.log('已发送全灭（直推）')
                return
            if self.sess.link and self.sess.link.kind == 'dongle':
                self.sess.link.realtime(2, bytes([0, 0, 0]))
                self.log('已发送全灭')
        except Exception as e:
            self.log('全灭失败: %s' % e)

    def step(self, d):
        self.addr.set(max(0, self.addr.get() + d))
        self.light(self.addr.get())

    def mark(self, verdict):
        a = self.addr.get()
        self.scan_rows[a] = verdict
        kv = f75proto.LED_TO_KEY.get(a, '未映射')
        self.scan_text.insert('end', 'LED %-3d %-12s %s\n' % (a, kv, {'yes': '亮', 'no': '无变化', 'maybe': '不确定'}[verdict]))
        self.scan_text.see('end')
        self.step(1)

    def export_scan(self):
        path = os.path.join(f75_tool.EVID_DIR, 'led-scan.csv')
        os.makedirs(f75_tool.EVID_DIR, exist_ok=True)
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['led_index', 'layout_source_guess', 'observed', 'note'])
            for a in sorted(self.scan_rows):
                w.writerow([a, f75proto.LED_TO_KEY.get(a, '(未映射)'), self.scan_rows[a], ''])
        self.log('已导出 ' + path)
        messagebox.showinfo('已导出', path)

    # ---------------- 备份
    def list_backups(self):
        self.backup_list.delete(0, 'end')
        d = f75_tool.BACKUP_DIR
        if not os.path.isdir(d):
            return
        for n in sorted(os.listdir(d)):
            if n.endswith('.json'):
                self.backup_list.insert('end', n)

    def do_restore(self):
        sel = self.backup_list.curselection()
        if not sel:
            return
        name = self.backup_list.get(sel[0])
        path = os.path.join(f75_tool.BACKUP_DIR, name)
        if not messagebox.askyesno('确认', '用 %s 覆盖当前键盘灯光？' % name):
            return
        try:
            with open(path, encoding='utf-8') as f:
                snap = json.load(f)
            self.sess.restore(snap)
            self.log('已恢复 ' + name)
            self.refresh_state()
        except Exception as e:
            messagebox.showerror('恢复失败', str(e))


def run():
    if tk is None:
        print('tkinter 不可用:', TK_ERROR)
        return
    root = tk.Tk()
    App(root)
    root.mainloop()
