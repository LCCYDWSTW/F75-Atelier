# -*- coding: utf-8 -*-
"""led_scan_gui.py — F75 灯位可视化检测器（R1.1）。

设计原则：
1. 只用直推通道 0x08（临时画面，不写闪存）点亮单个地址；
2. 所有判定由用户目视给出，程序不推断物理位置；
3. 每步自动落盘，支持暂停/跳过/重测/继续/紧急停止；
4. 退出时停止发送即可，不写任何持久化配置。
"""
import os, sys, json, csv, time, datetime, threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import f75hid, f75proto, f75_tool, r11_layout

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
except Exception as e:      # pragma: no cover
    tk = None
    TK_ERR = e
else:
    TK_ERR = None

FONT = ('Microsoft YaHei UI', 10)
FONT_S = ('Microsoft YaHei UI', 9)
FONT_BIG = ('Microsoft YaHei UI', 16, 'bold')
EVID = os.path.join(ROOT, 'evidence')
RESULT_PATH = os.path.join(EVID, 'led-scan-r11.json')

VERDICTS = [('ok', '正常发光', '#2f8f5b'), ('wrong', '位置错误', '#c8811a'),
            ('none', '没有发光', '#8a8a8a'), ('other', '其他区域也亮', '#7a4fb5')]


class Scanner:
    """扫描会话：持有连接、直推保活、结果集。"""

    def __init__(self, log):
        self.log = log
        self.sess = None
        self.direct = None
        self.results = {}
        self.before = {}
        self.order = []
        self.index = 0
        self.paused = True
        self.finished = False
        self.io_lock = threading.Lock()

    # ---------------- 连接
    def connect(self):
        self.sess = f75_tool.Session(log=self.log)
        self.sess.connect('wired')
        self.before = {
            'led': self.read_led().hex(),
            'colors': self.read_colors().hex(),
            'palette': self.sess.read_palette().hex(),
            'time': datetime.datetime.now().isoformat(timespec='seconds'),
        }
        self.direct = f75proto.DirectEngine(self.sess.link, count=126, hz=30, lock=self.io_lock)
        self.direct.start()
        return self.sess.link.kind_name

    def read_led(self):
        with self.io_lock:
            return self.sess.read_led()

    def read_colors(self):
        with self.io_lock:
            return self.sess.link.read_colors()

    def close(self):
        if self.direct:
            self.direct.stop()
            self.direct = None
        if self.sess:
            self.sess.close()

    # ---------------- 结果
    def load(self):
        if os.path.exists(RESULT_PATH):
            try:
                with open(RESULT_PATH, encoding='utf-8') as f:
                    data = json.load(f)
                self.results = data.get('results', {})
            except Exception as e:
                self.log('读取历史结果失败: %s' % e)

    def save(self):
        os.makedirs(EVID, exist_ok=True)
        data = {'updated': datetime.datetime.now().isoformat(timespec='seconds'),
                'device': {'vid': '258a', 'pid': '010c', 'model': '0xCD', 'link': 'wired'},
                'channel': '0x08 direct (volatile)',
                'before': self.before,
                'results': self.results}
        with open(RESULT_PATH, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)

    def export_csv(self, path):
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['led_index', '预期按键', '判定', '时间'])
            for addr in sorted(self.results, key=lambda x: int(x)):
                r = self.results[addr]
                w.writerow([addr, r.get('expect', ''), r.get('verdict', ''), r.get('time', '')])

    # ---------------- 队列
    def build_order(self, mode):
        if mode == 'sample':
            self.order = list(r11_layout.SAMPLE)
        else:
            self.order = list(range(0, 90)) + list(r11_layout.GAPS.keys())
        self.index = 0
        self.finished = False

    def current(self):
        if self.index >= len(self.order):
            return None
        return self.order[self.index]

    def advance(self):
        self.index += 1
        if self.index >= len(self.order):
            self.finished = True
            return None
        return self.order[self.index]

    def expect_text(self, addr):
        name = r11_layout.NAME_BY_LED.get(addr)
        if name:
            return '按键「%s」' % name
        return r11_layout.GAPS.get(addr, '未映射地址')

GAP_POS = {6: (58, 30, 44, 27), 84: (614, 30, 22, 27)}
for _i, _a in enumerate(range(90, 96)):
    GAP_POS[_a] = (30 + _i * 34, 280, 30, 20)


class App:
    def __init__(self, root):
        self.root = root
        self.sc = Scanner(self.log)
        self.busy = False
        root.title('F75 灯位可视化检测器 · R1.1')
        w, h = 1140, 730
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.geometry('%dx%d+%d+%d' % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 2 - 20)))
        root.configure(bg='#eef1ec')
        style = ttk.Style()
        try:
            style.theme_use('vista')
        except Exception:
            pass
        style.configure('TLabel', font=FONT)
        style.configure('TButton', font=FONT, padding=6)
        style.configure('TNotebook.Tab', font=FONT, padding=(14, 7))
        style.configure('Verdict.TButton', font=('Microsoft YaHei UI', 12, 'bold'))

        bar = ttk.Frame(root, padding=(12, 10))
        bar.pack(fill='x')
        ttk.Label(bar, text='F75 灯位可视化检测器', font=('Microsoft YaHei UI', 15, 'bold')).pack(side='left')
        self.status = ttk.Label(bar, text='未连接', foreground='#8a5a00')
        self.status.pack(side='left', padx=14)
        ttk.Button(bar, text='连接键盘（直推模式）', command=self.connect).pack(side='right', padx=4)
        self.stop_btn = ttk.Button(bar, text='■ 紧急停止', command=self.emergency)
        self.stop_btn.pack(side='right', padx=4)

        self.nb = ttk.Notebook(root)
        self.nb.pack(fill='both', expand=True, padx=12, pady=(0, 6))
        self.tab_scan = ttk.Frame(self.nb, padding=10)
        self.tab_strip = ttk.Frame(self.nb, padding=10)
        self.tab_direct = ttk.Frame(self.nb, padding=10)
        self.tab_help = ttk.Frame(self.nb, padding=10)
        self.nb.add(self.tab_scan, text='① 单灯扫描')
        self.nb.add(self.tab_strip, text='② 竖条灯专项')
        self.nb.add(self.tab_direct, text='③ 直推与安全')
        self.nb.add(self.tab_help, text='④ 说明')
        self.build_scan()
        self.build_strip()
        self.build_direct()
        self.build_help()

        box = ttk.Frame(root, padding=(12, 0, 12, 8))
        box.pack(fill='both')
        ttk.Label(box, text='日志').pack(anchor='w')
        self.logtext = tk.Text(box, height=5, font=('Consolas', 9), bg='#1e2420', fg='#d8e6dc')
        self.logtext.pack(fill='both', expand=True)
        root.protocol('WM_DELETE_WINDOW', self.on_close)
        root.bind('<Escape>', lambda e: self.emergency())

        self.sc.load()
        self.refresh_canvas()

    # ------------------------------------------------------------ 扫描页
    def build_scan(self):
        f = self.tab_scan
        left = ttk.Frame(f)
        left.pack(side='left', fill='both', expand=True)
        self.canvas = tk.Canvas(left, width=720, height=390, bg='#f7f8f5', highlightthickness=1,
                                highlightbackground='#cfd6cc')
        self.canvas.pack(anchor='nw', fill='x')
        self.canvas.bind('<Configure>', lambda e: self.refresh_canvas())

        right = ttk.Frame(f, width=352)
        right.pack(side='right', fill='y', padx=(12, 0))
        right.pack_propagate(False)

        ttk.Label(right, text='当前测试地址', font=FONT_S, foreground='#5a6a60').pack(anchor='w')
        self.addr_label = ttk.Label(right, text='—', font=('Consolas', 30, 'bold'))
        self.addr_label.pack(anchor='w')
        self.expect_label = ttk.Label(right, text='', font=FONT_BIG, foreground='#1d6b45')
        self.expect_label.pack(anchor='w', pady=(0, 6))
        self.hint_label = ttk.Label(right, text='点「开始」，键盘会逐个只点亮一颗灯。\n看清它在哪个键下面，再点对应的按钮。',
                                    font=FONT_S, foreground='#5a6a60', justify='left')
        self.hint_label.pack(anchor='w', pady=(0, 10))

        for key, (code, text, color) in enumerate(VERDICTS, start=1):
            b = tk.Button(right, text='%d. %s' % (key, text), font=('Microsoft YaHei UI', 11, 'bold'),
                          bg=color, fg='white', activebackground=color, relief='flat', height=1,
                          command=lambda c=code: self.record(c))
            b.pack(fill='x', pady=3)
        for i, (code, text, _c) in enumerate(VERDICTS, start=1):
            self.root.bind(str(i), lambda e, c=code: self.record(c))

        row = ttk.Frame(right)
        row.pack(fill='x', pady=(8, 2))
        ttk.Button(row, text='跳过', command=self.skip).pack(side='left', expand=True, fill='x', padx=2)
        ttk.Button(row, text='重测', command=self.retest).pack(side='left', expand=True, fill='x', padx=2)
        ttk.Button(row, text='上一步', command=self.undo).pack(side='left', expand=True, fill='x', padx=2)

        row2 = ttk.Frame(right)
        row2.pack(fill='x', pady=2)
        self.btn_start = ttk.Button(row2, text='▶ 开始抽样测试', command=lambda: self.start('sample'))
        self.btn_start.pack(side='left', expand=True, fill='x', padx=2)
        self.btn_pause = ttk.Button(row2, text='⏸ 暂停', command=self.pause, state='disabled')
        self.btn_pause.pack(side='left', expand=True, fill='x', padx=2)

        row3 = ttk.Frame(right)
        row3.pack(fill='x', pady=2)
        self.btn_full = ttk.Button(row3, text='▶ 全键验证（90+空位）', command=lambda: self.start('full'))
        self.btn_full.pack(side='left', expand=True, fill='x', padx=2)

        self.progress = ttk.Progressbar(right, maximum=100)
        self.progress.pack(fill='x', pady=(10, 2))
        self.progress_label = ttk.Label(right, text='未开始', font=FONT_S)
        self.progress_label.pack(anchor='w')
        self.stats_label = ttk.Label(right, text='', font=FONT_S, foreground='#40524a', justify='left')
        self.stats_label.pack(anchor='w', pady=(8, 0))

    # ------------------------------------------------------------ 竖条页
    def build_strip(self):
        f = self.tab_strip
        ttk.Label(f, text='Esc 与 F1 之间的竖条灯专项验证', font=('Microsoft YaHei UI', 14, 'bold')).pack(anchor='w')
        ttk.Label(f, text='背景：官方说明书与评测称它是「电量/状态指示灯」，不是 RGB 氛围灯。\n'
                          '本页只做两件事：用直推通道点亮地址 6，观察它是否响应；记录充电/快捷键等固件行为。',
                  font=FONT_S, foreground='#5a6a60', justify='left').pack(anchor='w', pady=(2, 10))

        stim = ttk.LabelFrame(f, text='刺激', padding=8)
        stim.pack(fill='x', pady=4)
        ttk.Button(stim, text='点亮地址 6（纯白 100%）', command=lambda: self.strip_stim(6, (255, 255, 255))).pack(side='left', padx=3)
        ttk.Button(stim, text='地址 6（纯白 20%）', command=lambda: self.strip_stim(6, (51, 51, 51))).pack(side='left', padx=3)
        ttk.Button(stim, text='地址 6（纯红）', command=lambda: self.strip_stim(6, (255, 0, 0))).pack(side='left', padx=3)
        ttk.Button(stim, text='对照：地址 5（LCtrl）', command=lambda: self.strip_stim(5, (255, 255, 255))).pack(side='left', padx=3)
        ttk.Button(stim, text='全部熄灭', command=self.strip_off).pack(side='left', padx=3)

        self.strip_q = [
            ('q1', '点亮地址 6 时，Esc 与 F1 之间的竖条有没有亮？', [('yes', '亮了'), ('no', '没亮'), ('na', '没看清')]),
            ('q2', '如果亮了，亮的方式是？', [('full', '整条一起亮'), ('part', '只有其中一段'), ('none', '没有亮')]),
            ('q3', '竖条亮的同时，Esc 键或 F1 键有没有也亮？', [('yes', '也亮了'), ('no', '没亮'), ('na', '没看清')]),
            ('q4', '竖条显示的颜色是否就是我们发的颜色（白/红）？', [('yes', '是'), ('no', '不是'), ('na', '不确定')]),
            ('q5', '从 100% 白切到 20% 白，竖条亮度有明显变化吗？', [('yes', '明显变暗'), ('no', '没变化'), ('na', '不确定')]),
            ('q6', '停止直推（全部熄灭）后，竖条是否回到原来的状态（例如电量显示）？', [('yes', '回到原状态'), ('no', '仍保持测试画面'), ('na', '不确定')]),
            ('q7', '现在键盘是否在充电？充电时竖条是否不看我们的白色、自己动画？', [('yes', '在充电，且未被我们控制'), ('no', '不在充电'), ('na', '不确定')]),
            ('q8', '按 Fn + 左 Shift，竖条灯效是否变化？', [('yes', '有变化'), ('no', '没变化'), ('na', '按了没反应/不确定')]),
            ('q9', '按 Fn + PgUp 切换灯效，竖条是否跟着变？', [('yes', '跟着变'), ('no', '不跟着变'), ('na', '不确定')]),
            ('q10', '拔插充电线时，竖条有没有闪烁或变化？', [('yes', '有'), ('no', '没有'), ('na', '没试')]),
        ]
        self.strip_answers = {}
        for qid, text in []:
            pass
        area = ttk.Frame(f)
        area.pack(fill='both', expand=True, pady=6)
        canvas = tk.Canvas(area, bg='#ffffff', highlightthickness=1, highlightbackground='#cfd6cc')
        sb = ttk.Scrollbar(area, orient='vertical', command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=inner, anchor='nw')
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')

        for qid, text, opts in self.strip_q:
            row = ttk.Frame(inner, padding=(4, 5))
            row.pack(fill='x')
            ttk.Label(row, text=text, wraplength=560, font=FONT, justify='left').pack(anchor='w')
            btns = ttk.Frame(row)
            btns.pack(anchor='w', pady=2)
            for val, label in opts:
                ttk.Button(btns, text=label,
                           command=lambda q=qid, v=val, t=text, o=opts: self.strip_answer(q, v, t, o)).pack(side='left', padx=3)

        ab = ttk.LabelFrame(inner, text='A/B 闪烁复测（判断竖条是否真被软件控制）', padding=8)
        ab.pack(fill='x', pady=8)
        ttk.Label(ab, text='点下面按钮后，程序会让地址 6 每 1.2 秒在「白」与「全灭」之间切换 10 次（共约 24 秒）。\n'
                           '如果竖条跟着同步闪烁 → 它确实受软件控制；如果它自顾自显示（例如电量）→ 它是固件管理的。',
                  font=FONT_S, justify='left').pack(anchor='w')
        ttk.Button(ab, text='开始 A/B 闪烁（24 秒）', command=self.strip_ab).pack(anchor='w', pady=4)
        abtns = ttk.Frame(ab)
        abtns.pack(anchor='w')
        ttk.Button(abtns, text='竖条跟着闪了', command=lambda: self.strip_answer('q_ab', 'yes',
                   'A/B 闪烁时竖条是否同步闪烁', [('yes', '跟着闪'), ('no', '没跟着闪')])).pack(side='left', padx=3)
        ttk.Button(abtns, text='竖条没反应', command=lambda: self.strip_answer('q_ab', 'no',
                   'A/B 闪烁时竖条是否同步闪烁', [('yes', '跟着闪'), ('no', '没跟着闪')])).pack(side='left', padx=3)
        ttk.Button(f, text='导出竖条专项结果', command=self.strip_export).pack(anchor='w', pady=6)

    def strip_ab(self):
        if not self.sc.direct:
            messagebox.showwarning('还没连接', '请先连接键盘')
            return
        self._ab_left = 10
        self._ab_on = True
        self.log('A/B 闪烁开始')
        self._ab_tick()

    def _ab_tick(self):
        if self._ab_left <= 0:
            if self.sc.direct:
                self.sc.direct.all_off()
            self.log('A/B 闪烁结束')
            return
        self._ab_on = not self._ab_on
        if self.sc.direct:
            self.sc.direct.set_only(6, (255, 255, 255) if self._ab_on else (0, 0, 0))
        self._ab_left -= 1
        self.root.after(1200, self._ab_tick)

    # ------------------------------------------------------------ 直推页
    def build_direct(self):
        f = self.tab_direct
        ttk.Label(f, text='直推通道（0x08）验证与安全', font=('Microsoft YaHei UI', 14, 'bold')).pack(anchor='w')
        ttk.Label(f, text='直推帧是临时画面：停发后键盘回到已保存灯效，不写板载闪存。本页所有操作都不写配置。',
                  font=FONT_S, foreground='#5a6a60').pack(anchor='w', pady=(2, 8))

        g1 = ttk.LabelFrame(f, text='单键颜色', padding=8)
        g1.pack(fill='x', pady=4)
        ttk.Button(g1, text='LED 0 红', command=lambda: self.direct_one(0, (255, 0, 0))).pack(side='left', padx=3)
        ttk.Button(g1, text='LED 0 绿', command=lambda: self.direct_one(0, (0, 255, 0))).pack(side='left', padx=3)
        ttk.Button(g1, text='LED 0 蓝', command=lambda: self.direct_one(0, (0, 0, 255))).pack(side='left', padx=3)

        g2 = ttk.LabelFrame(f, text='整体效果', padding=8)
        g2.pack(fill='x', pady=4)
        ttk.Button(g2, text='全键纯白', command=lambda: self.direct_all((255, 255, 255))).pack(side='left', padx=3)
        ttk.Button(g2, text='全键纯红', command=lambda: self.direct_all((255, 0, 0))).pack(side='left', padx=3)
        ttk.Button(g2, text='多键不同色（Esc 红 / F1 绿 / F2 蓝）', command=self.direct_multi).pack(side='left', padx=3)
        ttk.Button(g2, text='横向渐变', command=self.direct_gradient).pack(side='left', padx=3)
        ttk.Button(g2, text='全部熄灭', command=self.direct_off).pack(side='left', padx=3)

        g3 = ttk.LabelFrame(f, text='稳定性与持久性', padding=8)
        g3.pack(fill='x', pady=4)
        ttk.Button(g3, text='30 秒持续刷新测试', command=self.direct_soak).pack(side='left', padx=3)
        ttk.Button(g3, text='检查是否改动了持久配置', command=self.persist_check).pack(side='left', padx=3)
        ttk.Button(g3, text='提示用户确认按键输入', command=self.input_hint).pack(side='left', padx=3)
        self.soak_label = ttk.Label(g3, text='', font=FONT_S, foreground='#40524a')
        self.soak_label.pack(side='left', padx=10)

        g4 = ttk.LabelFrame(f, text='输出', padding=8)
        g4.pack(fill='both', expand=True, pady=4)
        self.direct_text = tk.Text(g4, height=14, font=('Consolas', 9), bg='#fbfcf9')
        self.direct_text.pack(fill='both', expand=True)

    def build_help(self):
        f = self.tab_help
        txt = (
            '这个工具做什么\n'
            '  逐个点亮 F75 的每一个灯位地址，由你看着实体键盘判断「亮在哪里」。\n'
            '  程序不推断物理位置，只记录你的判断。\n\n'
            '怎么用\n'
            '  1. 点右上「连接键盘」——只连接 USB 有线，2.4G 请在另一台工具里测。\n'
            '  2. 点「开始抽样测试」，先测 17 个有代表性的地址（约 1 分钟）。\n'
            '     这一步能立刻发现「地址表整体错位」这类问题。\n'
            '  3. 抽样没问题，再点「全键验证」，把 0..89 和空位 6/84/90..95 走一遍。\n'
            '  4. 每一步看键盘，然后按数字键 1/2/3/4 或点按钮：\n'
            '       1 正常发光      2 位置错误\n'
            '       3 没有发光      4 其他区域也亮\n'
            '  5. 看不清就按「重测」（会重新发一次），或按「跳过」。\n\n'
            '安全\n'
            '  · 只发直推帧（0x08），不写闪存、不改配置、不刷固件。\n'
            '  · 退出程序 = 停止发送，键盘会自己回到原来的灯效。\n'
            '  · 任何时候按「紧急停止」或 Esc 立刻全灭并停止发送。\n'
            '  · 结果每步自动保存到 evidence/led-scan-r11.json。\n'
        )
        tk.Message(f, text=txt, width=900, font=FONT, justify='left').pack(anchor='w')

    # ------------------------------------------------------------ 通用
    def log(self, msg):
        line = datetime.datetime.now().strftime('%H:%M:%S ') + str(msg) + '\n'
        if hasattr(self, 'logtext'):
            self.logtext.insert('end', line)
            self.logtext.see('end')

    def connect(self):
        try:
            kind = self.sc.connect()
            self.status.config(text='已连接 · ' + kind + ' · 直推保活中', foreground='#1d6b45')
            self.log('连接成功，已保存当前配置快照（只读，不回写）')
        except Exception as e:
            messagebox.showerror('连接失败', str(e))
            self.log('连接失败: %s' % e)

    def start(self, mode):
        if not self.sc.direct:
            messagebox.showwarning('还没连接', '请先点右上角「连接键盘」')
            return
        self.sc.build_order(mode)
        self.sc.paused = False
        self.btn_pause.config(state='normal', text='⏸ 暂停')
        self.log('开始%s测试，共 %d 个地址' % ('抽样' if mode == 'sample' else '全键', len(self.sc.order)))
        self.show_current()

    def show_current(self):
        addr = self.sc.current()
        if addr is None:
            self.finish()
            return
        self.sc.direct.set_only(addr, (255, 255, 255))
        self.addr_label.config(text='#%d' % addr)
        self.expect_label.config(text=self.sc.expect_text(addr))
        self.update_progress()
        self.refresh_canvas()

    def update_progress(self):
        total = max(1, len(self.sc.order))
        done = len([a for a in self.sc.order[:self.sc.index] if str(a) in self.sc.results])
        self.progress.config(value=100.0 * self.sc.index / total)
        self.progress_label.config(text='第 %d / %d 个' % (min(self.sc.index + 1, total), total))
        counts = {}
        for a in self.sc.order:
            r = self.sc.results.get(str(a))
            if r:
                counts[r['verdict']] = counts.get(r['verdict'], 0) + 1
        txt = '已完成 %d 个：' % done
        for code, name, _c in VERDICTS:
            txt += '%s %d  ' % (name, counts.get(code, 0))
        self.stats_label.config(text=txt)

    def record(self, verdict):
        if self.sc.paused or self.sc.current() is None:
            return
        addr = self.sc.current()
        self.sc.results[str(addr)] = {
            'verdict': verdict,
            'expect': self.sc.expect_text(addr),
            'time': datetime.datetime.now().isoformat(timespec='seconds'),
        }
        self.sc.save()
        self.log('地址 %d → %s' % (addr, dict((c, t) for c, t, _ in VERDICTS)[verdict]))
        self.sc.advance()
        self.show_current()

    def skip(self):
        if self.sc.current() is not None:
            self.log('跳过地址 %d' % self.sc.current())
            self.sc.advance()
            self.show_current()

    def retest(self):
        if self.sc.current() is not None:
            self.show_current()

    def undo(self):
        if self.sc.index > 0:
            self.sc.index -= 1
            a = str(self.sc.order[self.sc.index])
            if a in self.sc.results:
                del self.sc.results[a]
                self.sc.save()
            self.sc.finished = False
            self.show_current()

    def pause(self):
        self.sc.paused = not self.sc.paused
        self.btn_pause.config(text='▶ 继续' if self.sc.paused else '⏸ 暂停')
        if self.sc.paused and self.sc.direct:
            self.sc.direct.all_off()
            self.log('已暂停，画面已熄灭')
        else:
            self.show_current()

    def finish(self):
        self.sc.paused = True
        self.sc.finished = True
        if self.sc.direct:
            self.sc.direct.all_off()
        self.addr_label.config(text='完成')
        self.expect_label.config(text='全部测完')
        self.progress.config(value=100)
        self.stats_label.config(text='结果已保存到 evidence/led-scan-r11.json')
        self.log('本轮测试完成')

    def emergency(self):
        self.sc.paused = True
        if self.sc.direct:
            self.sc.direct.all_off()
        self.addr_label.config(text='已停止')
        self.expect_label.config(text='紧急停止：画面已熄灭')
        self.btn_pause.config(text='▶ 继续')
        self.log('紧急停止')
    # ------------------------------------------------------------ 画布
    def refresh_canvas(self):
        c = self.canvas
        c.delete('all')
        w = max(400, c.winfo_width())
        h = max(240, c.winfo_height())
        sx = (w - 20) / 660.0
        sy = (h - 16) / 300.0
        s = min(sx, sy)
        ox = 10
        oy = 8

        def box(name, led, x, y, kw, kh, dashed=False):
            x0 = ox + x * s
            y0 = oy + y * s
            x1 = x0 + kw * s
            y1 = y0 + kh * s
            r = self.sc.results.get(str(led))
            fill = '#ffffff'
            if r:
                fill = {'ok': '#cde9d6', 'wrong': '#f7e2bf', 'none': '#e6e6e6', 'other': '#e3d6f5'}.get(r['verdict'], '#ffffff')
            cur = (self.sc.current() == led) and not self.sc.paused
            outline = '#1d6b45' if cur else '#c3cbc0'
            width = 3 if cur else 1
            c.create_rectangle(x0, y0, x1, y1, fill=('#fff7cc' if cur else fill),
                               outline=outline, width=width,
                               dash=(3, 2) if dashed else ())
            fs = max(6, int(min(kw, kh) * s * 0.42))
            c.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=name, font=('Microsoft YaHei UI', fs))

        for name, led, x, y, kw, kh in r11_layout.KEYS:
            box(name, led, x, y, kw, kh)
        for led, (x, y, kw, kh) in GAP_POS.items():
            box('?%d' % led, led, x, y, kw, kh, dashed=True)
        kx, ky, kw, kh = r11_layout.KNOB
        x0 = ox + kx * s
        y0 = oy + ky * s
        c.create_oval(x0, y0, x0 + kw * s, y0 + kh * s, outline='#9aa5b0', width=2)
        c.create_text(x0 + kw * s / 2, y0 + kh * s / 2, text='旋钮', font=('Microsoft YaHei UI', 8))

        c.create_text(10, h - 6, anchor='w', font=FONT_S, fill='#5a6a60',
                      text='绿色=正常  橙色=位置错误  灰色=不亮  紫色=其他区域也亮  黄色框=当前测试  虚线=无按键位置')

    # ------------------------------------------------------------ 竖条
    def strip_stim(self, addr, rgb):
        if not self.sc.direct:
            messagebox.showwarning('还没连接', '请先连接键盘')
            return
        self.sc.direct.set_only(addr, rgb)
        self.log('竖条刺激：地址 %d 颜色 %s' % (addr, rgb))

    def strip_off(self):
        if self.sc.direct:
            self.sc.direct.all_off()
        self.log('竖条刺激：全部熄灭')

    def strip_answer(self, qid, val, text, opts=None):
        label = dict(opts or []).get(val, val)
        self.strip_answers[qid] = {'question': text, 'answer': val, 'label': label,
                                   'time': datetime.datetime.now().isoformat(timespec='seconds')}
        self.strip_export(silent=True)
        self.log('竖条 %s = %s' % (qid, label))

    def strip_export(self, silent=False):
        os.makedirs(EVID, exist_ok=True)
        path = os.path.join(EVID, 'r11-strip-led.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'updated': datetime.datetime.now().isoformat(timespec='seconds'),
                       'address': 6, 'answers': self.strip_answers}, f, ensure_ascii=False, indent=1)
        if not silent:
            self.log('竖条专项结果已导出 ' + path)
            messagebox.showinfo('已导出', path)

    # ------------------------------------------------------------ 直推
    def direct_one(self, addr, rgb):
        if not self.sc.direct:
            return
        self.sc.direct.set_only(addr, rgb)
        self.direct_text.insert('end', '单键 LED %d ← %s\n' % (addr, rgb))

    def direct_all(self, rgb):
        if not self.sc.direct:
            return
        self.sc.direct.set_frame([rgb] * 126)
        self.direct_text.insert('end', '全键 %s\n' % (rgb,))

    def direct_multi(self):
        if not self.sc.direct:
            return
        f = [(0, 0, 0)] * 126
        f[0] = (255, 0, 0)
        f[12] = (0, 255, 0)
        f[18] = (0, 0, 255)
        self.sc.direct.set_frame(f)
        self.direct_text.insert('end', '多键：Esc(0)=红 F1(12)=绿 F2(18)=蓝\n')

    def direct_gradient(self):
        if not self.sc.direct:
            return
        f = []
        for i in range(126):
            h = (i // 6) / 14.0
            r, g, b = hsv_to_rgb(h)
            f.append((r, g, b))
        self.sc.direct.set_frame(f)
        self.direct_text.insert('end', '横向渐变（按列着色，14 列）\n')

    def direct_off(self):
        if self.sc.direct:
            self.sc.direct.all_off()
        self.direct_text.insert('end', '全部熄灭\n')

    def direct_soak(self):
        if not self.sc.direct:
            return
        self.sc.direct.all_off()
        start_frames = self.sc.direct.frames_sent
        self.soak_data = {'t0': time.time(), 'start_frames': start_frames, 'samples': []}
        self.soak_label.config(text='30 秒测试进行中…')
        self.direct_text.insert('end', '开始 30 秒持续刷新测试（30 Hz）\n')
        self._soak_tick(30)

    def _soak_tick(self, left):
        if left <= 0:
            frames = self.sc.direct.frames_sent - self.soak_data['start_frames']
            dur = time.time() - self.sc.direct_since if hasattr(self, 'direct_since') else 30.0
            fps = frames / 30.0
            self.soak_label.config(text='完成：%d 帧 / 30 秒（约 %.1f Hz）' % (frames, fps))
            os.makedirs(EVID, exist_ok=True)
            with open(os.path.join(EVID, 'r11-direct-soak.json'), 'w', encoding='utf-8') as f:
                json.dump({'frames': frames, 'duration_s': 30, 'hz': round(fps, 1),
                           'target_hz': 30,
                           'time': datetime.datetime.now().isoformat(timespec='seconds')}, f, ensure_ascii=False, indent=1)
            self.direct_text.insert('end', '完成：%d 帧 / 30 秒（约 %.1f Hz）\n' % (frames, fps))
            return
        self.soak_label.config(text='30 秒测试进行中… 剩余 %d 秒' % left)
        self.root.after(1000, lambda: self._soak_tick(left - 1))

    def persist_check(self):
        """对比直推前后的持久配置，判断直推是否改写了板载数据。"""
        if not self.sc.sess:
            return
        try:
            led = self.sc.read_led().hex()
            col = self.sc.read_colors().hex()
            same_led = (led == self.sc.before.get('led'))
            same_col = (col == self.sc.before.get('colors'))
            msg = '灯光块: %s\n单键配色块: %s' % ('未改变' if same_led else '已改变！',
                                                '未改变' if same_col else '已改变！')
            self.direct_text.insert('end', '持久配置检查 → ' + msg.replace('\n', '  ') + '\n')
            os.makedirs(EVID, exist_ok=True)
            with open(os.path.join(EVID, 'r11-persist-check.json'), 'w', encoding='utf-8') as f:
                json.dump({'time': datetime.datetime.now().isoformat(timespec='seconds'),
                           'led_unchanged': same_led, 'colors_unchanged': same_col,
                           'led_before': self.sc.before.get('led'), 'led_after': led,
                           'colors_before': self.sc.before.get('colors'), 'colors_after': col},
                          f, ensure_ascii=False, indent=1)
            if not (same_led and same_col):
                messagebox.showwarning('发现变化', '直推期间持久配置发生变化，请查看证据文件。')
        except Exception as e:
            self.log('检查失败: %s' % e)

    def input_hint(self):
        self.direct_text.insert('end', '请在键盘上连续打字 10 秒，观察是否卡顿/丢字，然后记录结论。\n')
        messagebox.showinfo('输入测试', '现在请用这把键盘连续打字 10 秒（例如打一段中文），观察有没有卡顿、丢字、重复。\n\n'
                                        '同时灯效应保持你刚才设置的画面。完成后按确定。')

    # ------------------------------------------------------------ 关闭
    def on_close(self):
        try:
            if self.sc.direct:
                self.sc.direct.all_off()
                time.sleep(0.2)
        except Exception:
            pass
        try:
            self.sc.save()
            self.sc.close()
        except Exception:
            pass
        self.root.destroy()


def hsv_to_rgb(h):
    h = h % 1.0
    i = int(h * 6)
    f = h * 6 - i
    q = int(255 * (1 - f))
    t = int(255 * f)
    return [(255, t, 0), (q, 255, 0), (0, 255, t), (0, q, 255), (t, 0, 255), (255, 0, q)][i % 6]


def main():
    if tk is None:
        print('tkinter 不可用:', TK_ERR)
        return
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()