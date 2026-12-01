# -*- coding: utf-8 -*-
"""strip_probe_gui.py — 竖条灯专项：用户按 Fn+左Shift，程序同步观测 HID 变化。
只读，不写配置。"""
import os, sys, time, json, threading, traceback
import tkinter as tk
from tkinter import ttk, messagebox
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strip_probe
from strip_probe import Probe, EVID

BG = '#1e2226'; CARD = '#272c31'; INK = '#e8eef0'; MUT = '#9aa6ad'
ACC = '#85c9c4'; WARN = '#e0b066'; BAD = '#e08b7a'

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('F75 竖条灯专项检测（只读）')
        self.geometry('900x640')
        self.configure(bg=BG)
        self.probe = None
        self.mode = '-'
        self.base = None
        self.round = 0
        self.rounds = []
        self.auto_stop = False
        self.monitor_stop = False
        self._build()
        self.after(200, self.connect)

    # ---------------- UI
    def _build(self):
        tk.Label(self, text='Esc–F1 竖条灯专项检测', bg=BG, fg=INK,
                 font=('Microsoft YaHei UI', 16, 'bold')).pack(anchor='w', padx=16, pady=(12, 2))
        tk.Label(self, text='程序只做只读观测：不发未知命令、不写板载配置、不记录按键内容。',
                 bg=BG, fg=MUT, font=('Microsoft YaHei UI', 9)).pack(anchor='w', padx=16)

        top = tk.Frame(self, bg=CARD); top.pack(fill='x', padx=16, pady=10)
        self.lb_mode = tk.Label(top, text='连接方式：检测中…', bg=CARD, fg=INK,
                                font=('Microsoft YaHei UI', 11, 'bold'))
        self.lb_mode.pack(side='left', padx=12, pady=10)
        self.lb_bat = tk.Label(top, text='电量：-', bg=CARD, fg=MUT, font=('Microsoft YaHei UI', 9))
        self.lb_bat.pack(side='left', padx=8)
        self.lb_state = tk.Label(top, text='状态：未记录基线', bg=CARD, fg=WARN, font=('Microsoft YaHei UI', 9))
        self.lb_state.pack(side='right', padx=12)

        step = tk.Frame(self, bg=BG); step.pack(fill='x', padx=16)
        tk.Label(step, text='操作步骤', bg=BG, fg=ACC,
                 font=('Microsoft YaHei UI', 10, 'bold')).pack(anchor='w')
        txt = ('1. 点「记录基线快照」。\n'
               '2. 在键盘上按一次 Fn + 左Shift（切换竖条灯效），等 1 秒。\n'
               '3. 点「记录本轮」——程序会对比前后配置块并显示变化。\n'
               '4. 重复 5~8 次（每次切换一个灯效），最后点「导出证据」。')
        tk.Label(step, text=txt, bg=BG, fg=INK, justify='left',
                 font=('Microsoft YaHei UI', 10)).pack(anchor='w', pady=(2, 8))

        btns = tk.Frame(self, bg=BG); btns.pack(fill='x', padx=16)
        self.btn_base = self._btn(btns, '① 记录基线快照', self.baseline, ACC)
        self.btn_round = self._btn(btns, '② 记录本轮（我已按 Fn+左Shift）', self.round_rec, '#6fa8dc')
        self.btn_auto = self._btn(btns, '自动连续记录（10 轮）', self.auto_rec, '#8fbf7f')
        self.btn_export = self._btn(btns, '导出证据 JSON', self.export, '#c9a0dc')
        self.btn_monitor = self._btn(btns, '开始实时监控', self.toggle_monitor, '#d6a35f')

        mid = tk.Frame(self, bg=BG); mid.pack(fill='both', expand=True, padx=16, pady=8)
        left = tk.Frame(mid, bg=BG); left.pack(side='left', fill='both', expand=True)
        tk.Label(left, text='实时日志', bg=BG, fg=ACC, font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w')
        self.log = tk.Text(left, bg='#12161a', fg=INK, insertbackground=INK, height=18,
                           font=('Consolas', 9), relief='flat')
        self.log.pack(fill='both', expand=True)
        self.log.tag_config('ok', foreground='#8fd6a0')
        self.log.tag_config('warn', foreground=WARN)
        self.log.tag_config('bad', foreground=BAD)
        self.log.tag_config('info', foreground=MUT)

        right = tk.Frame(mid, bg=BG); right.pack(side='right', fill='y', padx=(10, 0))
        tk.Label(right, text='各轮结果', bg=BG, fg=ACC, font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w')
        self.tree = ttk.Treeview(right, columns=('n', 'b12', 'mode', 'led', 'colors'), show='headings', height=14)
        for c, w in (('n', 40), ('b12', 56), ('mode', 56), ('led', 70), ('colors', 70)):
            self.tree.heading(c, text={'n': '轮', 'b12': '0x12', 'mode': '模式', 'led': '灯光块', 'colors': '配色'}[c])
            self.tree.column(c, width=w, anchor='center')
        self.tree.pack(fill='y')

        self.status = tk.Label(self, text='就绪', bg=BG, fg=MUT, anchor='w', font=('Microsoft YaHei UI', 9))
        self.status.pack(fill='x', padx=16, pady=(0, 10))

    def _btn(self, parent, text, cmd, color):
        b = tk.Button(parent, text=text, command=cmd, bg=color, fg='#16221f', relief='flat',
                      font=('Microsoft YaHei UI', 9, 'bold'), padx=10, pady=6)
        b.pack(side='left', padx=(0, 8), pady=2)
        return b

    # ---------------- 逻辑
    def connect(self):
        try:
            self.probe = Probe()
            mode = self.probe.connect()
            self.mode = 'USB 有线' if mode == 'wired' else '2.4G 无线'
            self.lb_mode.config(text='连接方式：' + self.mode)
            self.write('已连接：' + self.mode, 'ok')
            bat = self.probe.read_battery() if mode == 'dongle' else None
            self.lb_bat.config(text='电量：' + (str(bat) + '%' if bat else '不适用（有线）'))
            self.status.config(text='设备就绪，请先记录基线')
        except Exception as e:
            self.lb_mode.config(text='连接方式：未找到设备')
            self.write('连接失败：' + str(e), 'bad')
            self.status.config(text='未连接')

    def write(self, msg, tag='info'):
        t = time.strftime('%H:%M:%S')
        self.log.insert('end', f'[{t}] {msg}\n', tag)
        self.log.see('end')

    def baseline(self):
        if not self.probe: return
        try:
            led = self.probe.stable_led()
            if led is None:
                self.write('灯光块读不稳定（键盘可能在播放动画），请再试一次', 'warn'); return
            self.base = self.probe.snapshot()
            self.base['led'] = {'len': 128, 'sha': __import__('hashlib').sha256(led).hexdigest()[:16],
                                'hex': led.hex()}
            self.round = 0
            self.rounds = []
            for i in self.tree.get_children(): self.tree.delete(i)
            self.write('基线已记录：LED %s / 配色 %s / 调色板 %s / 电量 %s' % (
                self.base['led'].get('sha'), self.base['colors'].get('sha'),
                self.base['palette'].get('sha'), self.base.get('battery')), 'ok')
            self.lb_state.config(text='状态：基线已记录，等待你按 Fn+左Shift', fg=ACC)
            self.status.config(text='请按 Fn + 左Shift 切换竖条灯效，然后点「记录本轮」')
        except Exception as e:
            self.write('记录基线失败：' + str(e), 'bad')

    def round_rec(self, auto=False):
        if not self.probe or not self.base:
            self.write('请先记录基线', 'warn'); return None
        try:
            led_stable = self.probe.stable_led()
            if led_stable is None:
                self.write('本轮读不稳定，已跳过（请稍等再试）', 'warn'); return None
            cur = self.probe.snapshot()
            cur['led'] = {'len': 128, 'sha': __import__('hashlib').sha256(led_stable).hexdigest()[:16],
                          'hex': led_stable.hex()}
            d = strip_probe.diff_blocks(self.base, cur)
            self.round += 1
            n = self.round
            led = d.get('led', {}).get('count', 0)
            col = d.get('colors', {}).get('count', 0)
            pal = d.get('palette', {}).get('count', 0)
            self.tree.insert('', 'end', values=(n,
                ('0x%02X' % entry['led_0x12']) if entry.get('led_0x12') is not None else '-',
                entry.get('led_mode') if entry.get('led_mode') is not None else '-',
                led, col))
            led_hex = cur['led'].get('hex', '')
            entry = {'round': n, 't': time.time(), 'diff': d,
                     'battery': cur.get('battery'),
                     'led_sha': cur['led'].get('sha'),
                     'led_mode': int(led_hex[20:22], 16) if len(led_hex) > 22 else None,
                     'led_0x12': int(led_hex[36:38], 16) if len(led_hex) > 38 else None,
                     'led_hex': led_hex,
                     'colors_sha': cur['colors'].get('sha'),
                     'palette_sha': cur['palette'].get('sha')}
            self.rounds.append(entry)
            if d:
                parts = []
                for k, v in d.items():
                    if 'count' in v:
                        first = ', '.join('0x%02X:%02X->%02X' % (i, a, b) for i, a, b in v['first'][:6])
                        parts.append('%s %d 字节变化（%s）' % (k, v['count'], first))
                    else:
                        parts.append(k + ' 长度变化')
                self.write('第 %d 轮：主机侧有变化 → %s（0x12=%s, 模式=%s）' % (
                    n, '；'.join(parts),
                    ('0x%02X' % entry['led_0x12']) if entry.get('led_0x12') is not None else '-',
                    entry.get('led_mode')), 'warn')
                self.lb_state.config(text='状态：检测到变化（第 %d 轮）' % n, fg=WARN)
            else:
                self.write('第 %d 轮：配置块无变化（0x12=%s, 模式=%s）' % (
                    n, ('0x%02X' % entry['led_0x12']) if entry.get('led_0x12') is not None else '-',
                    entry.get('led_mode')), 'ok')
                self.lb_state.config(text='状态：本轮无变化（已累计 %d 轮）' % n, fg=MUT)
            uns = self.probe.unsolicited() if self.mode == '2.4G 无线' else []
            if uns:
                self.write('   同期收到 %d 个非请求应答包（可能是键盘主动上报）：%s' % (
                    len(uns), ', '.join(h[:20] for _, h in uns[:3])), 'warn')
                self.rounds[-1]['unsolicited'] = [h for _, h in uns]
            self.status.config(text='可以继续：再按一次 Fn+左Shift，然后点「记录本轮」')
            return d
        except Exception as e:
            self.write('记录本轮失败：' + str(e), 'bad')
            return None

    def auto_rec(self):
        if not self.probe or not self.base:
            messagebox.showinfo('提示', '请先点「记录基线快照」')
            return
        if self.auto_stop:
            self.auto_stop = False; return
        self.auto_stop = True
        self.write('自动模式：每 4 秒记录一轮，共 10 轮。请在提示期间按 Fn+左Shift。', 'info')

        def run():
            for i in range(10):
                if not self.auto_stop: break
                self.after(0, lambda i=i: self.status.config(text=f'第 {i+1}/10 轮：现在按 Fn+左Shift'))
                time.sleep(4)
                if not self.auto_stop: break
                self.after(0, self.round_rec)
                time.sleep(0.5)
            self.auto_stop = False
            self.after(0, lambda: self.status.config(text='自动记录结束，可导出证据'))
        threading.Thread(target=run, daemon=True).start()

    def toggle_monitor(self):
        if self.monitor_stop:
            self.monitor_stop = False
            self.btn_monitor.config(text='开始实时监控')
            return
        if not self.probe: return
        self.monitor_stop = True
        self.btn_monitor.config(text='停止实时监控')
        self.write('实时监控已开启（只读，每 1.5 秒读一次灯光块）', 'info')

        if self.base is None:
            self.baseline()
        def loop():
            last = bytes.fromhex(self.base['led']['hex']) if self.base and 'hex' in self.base['led'] else None
            while self.monitor_stop:
                try:
                    b = self.probe.stable_led()
                    if b is None:
                        continue
                    if last is not None and b != last:
                        d = strip_probe.diff_blocks(
                            {'led': {'hex': last.hex()}}, {'led': {'hex': b.hex()}})
                        self.after(0, lambda b=b, d=d: self._auto_record(b, d))
                    last = b
                except Exception as e:
                    self.write('监听读取失败：' + str(e), 'bad')
                time.sleep(0.8)
        threading.Thread(target=loop, daemon=True).start()

    def _auto_record(self, block, diff):
        n = len(self.rounds) + 1
        entry = {'round': n, 't': time.time(), 'diff': diff, 'battery': self.probe.read_battery(),
                 'led_mode': block[10], 'led_0x12': block[0x12], 'led_hex': block.hex()}
        self.rounds.append(entry)
        self.tree.insert('', 'end', values=(n, '0x%02X' % block[0x12], block[10],
                                            diff.get('led', {}).get('count', 0), 0))
        detail = ', '.join('0x%02X:%d->%d' % (i, a, b) for i, a, b in diff.get('led', {}).get('first', [])[:8])
        self.write('自动记录第 %d 轮：0x12=0x%02X 模式=%d  变化：%s' % (n, block[0x12], block[10], detail), 'warn')
        self.lb_state.config(text='状态：已自动记录 %d 次变化' % n, fg=WARN)
        self._save_quiet()

    def _save_quiet(self):
        try:
            data = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': self.mode,
                    'baseline': {k: (v.get('sha') if isinstance(v, dict) else v) for k, v in (self.base or {}).items()},
                    'rounds': self.rounds}
            os.makedirs(EVID, exist_ok=True)
            json.dump(data, open(os.path.join(EVID, 'strip-live.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
        except Exception:
            pass

    def export(self):
        data = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': self.mode,
                'baseline': {k: (v.get('sha') if isinstance(v, dict) else v) for k, v in (self.base or {}).items()},
                'rounds': self.rounds}
        os.makedirs(EVID, exist_ok=True)
        path = os.path.join(EVID, 'strip-probe-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
        json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        self.write('已导出：' + path, 'ok')
        self.status.config(text='已导出证据：' + os.path.basename(path))
        messagebox.showinfo('已保存', path)


if __name__ == '__main__':
    App().mainloop()