// .NET 8 Windows / WinForms. Presentation only: no HID, no service, no persistence.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace F75.Atelier.Presentation;

public sealed record QuickState(bool Online, string Link, string Owner, bool On, int Brightness, int Speed, string Effect, string Color);
public sealed record QuickPatch(bool? On=null, int? Brightness=null, int? Speed=null, string? Effect=null, string? Color=null, bool ClearPerKey=false);
public interface IQuickController
{
    QuickState Snapshot { get; }
    event Action? StateChanged;
    // Must queue through the SAME backend as web; return only after accepted/applied or throw.
    Task ApplyAsync(QuickPatch patch);
    void OpenWeb();
}

public sealed class F75QuickFlyout : Form
{
    static readonly Color Bg=Color.FromArgb(34,35,37), Panel=Color.FromArgb(47,49,51), Ink=Color.FromArgb(237,240,238), Muted=Color.FromArgb(168,175,174), Accent=Color.FromArgb(133,201,196), Line=Color.FromArgb(60,63,65);
    readonly IQuickController controller;
    readonly TableLayoutPanel root;
    readonly Label status, brightnessValue, speedValue, error;
    readonly SwitchButton power;
    readonly SwatchButton custom;
    readonly SoftSlider brightness, speed;
    readonly Panel speedPanel;
    readonly ComboBox effect;
    readonly Dictionary<string,SwatchButton> swatches=new(StringComparer.OrdinalIgnoreCase);
    readonly System.Windows.Forms.Timer debounce=new(){Interval=70};
    readonly IStripQuickController? stripStripRow;
    readonly StripQuickRow? stripRow;
    QuickPatch? pending; bool applying, updating, dialogOpen, disposed;
    static readonly (string Id,string Label)[] Effects={ ("solid","常亮"),("breathing","呼吸"),("rainbow","彩虹"),("wave","波浪"),("starlight","星光") };
    static readonly string[] Palette={"#F6F5EE","#8AD0E0","#B9A7ED","#EFABC5","#F3CA91","#91D4B5"};
    public F75QuickFlyout(IQuickController controller)
    {
        this.controller=controller??throw new ArgumentNullException(nameof(controller));
        AutoScaleMode=AutoScaleMode.Dpi; AutoScaleDimensions=new SizeF(96,96); FormBorderStyle=FormBorderStyle.None; ShowInTaskbar=false; StartPosition=FormStartPosition.Manual; TopMost=true; BackColor=Bg; ForeColor=Ink; Font=new Font("Microsoft YaHei UI",10f); Padding=new Padding(17,14,17,14); ClientSize=new Size(328,335); DoubleBuffered=true; KeyPreview=true;
        root=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=8,BackColor=Bg,Margin=Padding.Empty,Padding=Padding.Empty};root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));foreach(var h in new[]{57,1,65,70,43,51,52,40})root.RowStyles.Add(new RowStyle(SizeType.Absolute,h));Controls.Add(root);
        var header=Row(); var name=LabelOf("AULA F75",15,Ink,true); name.Location=new Point(0,0);status=LabelOf("连接中…",9,Muted);status.Location=new Point(0,32);header.Controls.Add(name);header.Controls.Add(status);power=new SwitchButton{Size=new Size(43,26),Anchor=AnchorStyles.Right|AnchorStyles.Top,AccessibleName="按键背光"};header.Controls.Add(power);header.Resize+=(_,_)=>power.Location=new Point(header.ClientSize.Width-power.Width,8);power.Click+=(_,_)=>{if(!updating)Submit(new QuickPatch(On:!power.On),true);};root.Controls.Add(header,0,0);
        root.Controls.Add(new Panel{Dock=DockStyle.Fill,BackColor=Line,Margin=Padding.Empty},0,1);
        var br=Row();var bl=LabelOf("亮度",10,Ink);bl.Location=new Point(0,12);brightnessValue=LabelOf("67%",9,Muted);brightnessValue.Anchor=AnchorStyles.Right|AnchorStyles.Top;br.Controls.Add(bl);br.Controls.Add(brightnessValue);brightness=new SoftSlider(9){AccessibleName="亮度",Anchor=AnchorStyles.Left|AnchorStyles.Right|AnchorStyles.Top,Height=24};br.Controls.Add(brightness);br.Resize+=(_,_)=>{brightnessValue.Location=new Point(br.ClientSize.Width-brightnessValue.Width,12);brightness.SetBounds(0,34,br.ClientSize.Width,24);};brightness.ValueChanged+=(_,_)=>{if(!updating){brightnessValue.Text=$"{Math.Round(brightness.Value*100d/9)}%";Submit(new QuickPatch(Brightness:brightness.Value),false);}};root.Controls.Add(br,0,2);
        var cr=Row();var cl=LabelOf("灯光颜色",10,Ink);cl.Location=new Point(0,1);cr.Controls.Add(cl);var flow=new FlowLayoutPanel{Location=new Point(0,28),Height=37,Anchor=AnchorStyles.Top|AnchorStyles.Left|AnchorStyles.Right,WrapContents=false,Margin=Padding.Empty,Padding=new Padding(2,2,0,0),BackColor=Bg};cr.Controls.Add(flow);cr.Resize+=(_,_)=>flow.Width=cr.ClientSize.Width;foreach(string c in Palette){var b=new SwatchButton(c){Size=new Size(29,29),Margin=new Padding(0,0,8,0),AccessibleName="颜色 "+c};swatches[c]=b;b.Click+=(_,_)=>Submit(new QuickPatch(On:true,Effect:"solid",Color:c,ClearPerKey:true),true);flow.Controls.Add(b);}custom=new SwatchButton(null){Size=new Size(29,29),Margin=Padding.Empty,AccessibleName="自定义颜色"};custom.Click+=(_,_)=>ChooseColor();flow.Controls.Add(custom);root.Controls.Add(cr,0,3);
        var er=Row();var el=LabelOf("灯效",10,Ink);el.Location=new Point(0,9);er.Controls.Add(el);effect=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,DrawMode=DrawMode.OwnerDrawFixed,FlatStyle=FlatStyle.Flat,BackColor=Panel,ForeColor=Ink,Width=136,Height=31,IntegralHeight=false,DropDownHeight=155,ItemHeight=25,AccessibleName="灯效"};foreach(var m in Effects)effect.Items.Add(m.Label);effect.DrawItem+=(_,e)=>{if(e.Index<0)return;bool sel=(e.State&DrawItemState.Selected)!=0;using var b=new SolidBrush(sel?Color.FromArgb(62,81,78):Panel);e.Graphics.FillRectangle(b,e.Bounds);var tx=e.Bounds;tx.X+=8;tx.Width-=8;TextRenderer.DrawText(e.Graphics,effect.Items[e.Index]?.ToString()??"",Font,tx,sel?Color.White:Ink,TextFormatFlags.Left|TextFormatFlags.VerticalCenter);};effect.SelectedIndexChanged+=(_,_)=>{if(!updating&&effect.SelectedIndex>=0){var id=Effects[effect.SelectedIndex].Id;SetSpeedVisible(id!="solid");Submit(new QuickPatch(On:true,Effect:id),true);}};er.Controls.Add(effect);er.Resize+=(_,_)=>effect.Location=new Point(er.ClientSize.Width-effect.Width,3);root.Controls.Add(er,0,4);
        speedPanel=Row();var sl=LabelOf("速度",10,Ink);sl.Location=new Point(0,0);speedPanel.Controls.Add(sl);speedValue=LabelOf("2/4",9,Muted);speedPanel.Controls.Add(speedValue);speed=new SoftSlider(4){AccessibleName="速度",Height=24};speedPanel.Controls.Add(speed);speedPanel.Resize+=(_,_)=>{speedValue.Location=new Point(speedPanel.ClientSize.Width-speedValue.Width,0);speed.SetBounds(0,21,speedPanel.ClientSize.Width,24);};speed.ValueChanged+=(_,_)=>{if(!updating){speedValue.Text=$"{speed.Value}/4";Submit(new QuickPatch(Speed:speed.Value),false);}};root.Controls.Add(speedPanel,0,5);
        stripStripRow = controller as IStripQuickController;
        if (stripStripRow != null)
        {
            stripRow = new StripQuickRow(stripStripRow) { Dock = DockStyle.Fill, Margin = Padding.Empty };
            root.Controls.Add(stripRow, 0, 6);
        }
        root.RowStyles[6].Height = stripStripRow != null ? ScaleLogical(52) : 0;

        var foot=Row();error=LabelOf("",8,Color.FromArgb(245,166,142));error.AutoEllipsis=true;error.AutoSize=false;error.SetBounds(0,0,294,16);error.Visible=false;foot.Controls.Add(error);var advanced=new Button{Text="高级灯光设置  ›",FlatStyle=FlatStyle.Flat,BackColor=Panel,ForeColor=Accent,TextAlign=ContentAlignment.MiddleLeft,Height=32,TabStop=true,AccessibleName="打开完整网页控制台"};advanced.FlatAppearance.BorderSize=0;advanced.Click+=(_,_)=>{controller.OpenWeb();Hide();};foot.Controls.Add(advanced);foot.Resize+=(_,_)=>advanced.SetBounds(0,error.Visible?18:4,foot.ClientSize.Width,32);root.Controls.Add(foot,0,7);
        debounce.Tick+=(_,_)=>{debounce.Stop();_ = FlushAsync();};controller.StateChanged+=Changed;Deactivate+=(_,_)=>{if(!dialogOpen&&!effect.DroppedDown)Hide();};KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Escape&&!effect.DroppedDown){Hide();e.Handled=true;}};RefreshState();
    }
    static Panel Row()=>new(){Dock=DockStyle.Fill,Margin=Padding.Empty,Padding=Padding.Empty,BackColor=Bg};
    static Label LabelOf(string text,float size,Color c,bool bold=false)=>new(){Text=text,AutoSize=true,Font=new Font("Microsoft YaHei UI",size,bold?FontStyle.Bold:FontStyle.Regular),ForeColor=c,BackColor=Color.Transparent};
    void Changed(){if(disposed||!IsHandleCreated)return;try{BeginInvoke((Action)(()=>{if(!disposed&&!applying&&pending==null)RefreshState();}));}catch(InvalidOperationException){}}
    void RefreshState(){if(disposed)return;var s=controller.Snapshot;updating=true;try{status.Text=s.Online?(s.Link=="wired"?"●  USB 已连接":"●  2.4G 已连接"):"○  键盘未连接";status.ForeColor=s.Online?Accent:Muted;power.On=s.On;brightness.Value=Math.Clamp(s.Brightness,0,9);brightnessValue.Text=$"{Math.Round(brightness.Value*100d/9)}%";speed.Value=Math.Clamp(s.Speed,0,4);speedValue.Text=$"{speed.Value}/4";int i=Array.FindIndex(Effects,m=>m.Id==s.Effect);effect.SelectedIndex=i<0?0:i;SetSpeedVisible(s.Effect!="solid");power.Enabled=brightness.Enabled=speed.Enabled=effect.Enabled=custom.Enabled=s.Online;try{stripRow?.RefreshSnapshot();}catch(Exception){}foreach(var kv in swatches){kv.Value.Selected=kv.Key.Equals(s.Color,StringComparison.OrdinalIgnoreCase);kv.Value.Enabled=s.Online;}}finally{updating=false;}}
    void SetSpeedVisible(bool v){speedPanel.Visible=v;root.RowStyles[5].Height=v?ScaleLogical(51):0;int stripH=stripStripRow!=null?52:0;int h=57+1+65+70+43+(v?51:0)+stripH+(error.Visible?54:40)+28;root.RowStyles[6].Height=ScaleLogical(stripH);root.RowStyles[7].Height=ScaleLogical(error.Visible?54:40);ClientSize=new Size(ScaleLogical(328),ScaleLogical(h));}
    int ScaleLogical(int n)=>(int)Math.Round(n*DeviceDpi/96d);
    void Submit(QuickPatch p,bool immediate){if(!controller.Snapshot.Online)return;pending=Merge(pending,p);error.Visible=false;debounce.Stop();if(immediate)_=FlushAsync();else debounce.Start();}
    static QuickPatch Merge(QuickPatch? a,QuickPatch b)=>new(b.On??a?.On,b.Brightness??a?.Brightness,b.Speed??a?.Speed,b.Effect??a?.Effect,b.Color??a?.Color,b.ClearPerKey||(a?.ClearPerKey??false));
    async Task FlushAsync(){if(applying||disposed)return;applying=true;try{while(pending!=null&&!disposed){var p=pending;pending=null;await controller.ApplyAsync(p);}}catch(Exception e){pending=null;if(!disposed){error.Text=e.Message;error.Visible=true;}}finally{applying=false;if(!disposed)RefreshState();}}
    void ChooseColor(){if(!controller.Snapshot.Online)return;dialogOpen=true;try{using var d=new ColorDialog{FullOpen=true,Color=ColorTranslator.FromHtml(controller.Snapshot.Color)};if(d.ShowDialog(this)==DialogResult.OK)Submit(new QuickPatch(On:true,Effect:"solid",Color:"#"+d.Color.R.ToString("X2")+d.Color.G.ToString("X2")+d.Color.B.ToString("X2"),ClearPerKey:true),true);}finally{dialogOpen=false;}}
    /// 微调：按最后一个可见控件的底部收紧窗口高度，去掉底部多余留白
    public void FitToContent()
    {
        if (root == null) return;
        int bottom = LeafBottom(root, 0);
        int w = ClientSize.Width;
        int h = root.Top + bottom + Padding.Bottom;
        if (h > 0 && h != ClientSize.Height) ClientSize = new Size(w, h);
    }

    static int LeafBottom(Control parent, int offsetY)
    {
        int max = 0;
        foreach (Control c in parent.Controls)
        {
            if (!c.Visible) continue;
            int top = offsetY + c.Top;
            if (c.HasChildren) max = Math.Max(max, LeafBottom(c, top));
            else max = Math.Max(max, top + c.Height);
        }
        return max;
    }

    public void ShowAt(Point anchor){RefreshState();var work=Screen.FromPoint(anchor).WorkingArea;Location=new Point(Math.Max(work.Left,Math.Min(anchor.X-Width/2,work.Right-Width)),Math.Max(work.Top,Math.Min(anchor.Y-Height-8,work.Bottom-Height)));Show();Activate();}
    protected override void OnSizeChanged(EventArgs e){base.OnSizeChanged(e);if(Width>0&&Height>0){using var p=Round(new Rectangle(0,0,Width,Height),Math.Max(8,ScaleLogical(14)));var old=Region;Region=new Region(p);old?.Dispose();}}
    protected override void Dispose(bool disposing){if(disposing&&!disposed){disposed=true;controller.StateChanged-=Changed;debounce.Dispose();}base.Dispose(disposing);}
    static GraphicsPath Round(Rectangle r,int rad){var p=new GraphicsPath();int d=rad*2;p.AddArc(r.Left,r.Top,d,d,180,90);p.AddArc(r.Right-d,r.Top,d,d,270,90);p.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);p.AddArc(r.Left,r.Bottom-d,d,d,90,90);p.CloseFigure();return p;}
    sealed class SwitchButton:Control{bool on;public bool On{get=>on;set{on=value;Invalidate();}}public SwitchButton(){SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.Selectable,true);TabStop=true;Cursor=Cursors.Hand;}protected override void OnPaint(PaintEventArgs e){e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;using var p=Round(new Rectangle(1,1,Width-2,Height-2),Math.Max(2,(Height-3)/2));using var b=new SolidBrush(On&&Enabled?Accent:Color.FromArgb(78,82,84));e.Graphics.FillPath(b,p);int d=Height-10;using var w=new SolidBrush(Color.White);e.Graphics.FillEllipse(w,On?Width-d-5:5,5,d,d);if(Focused)ControlPaint.DrawFocusRectangle(e.Graphics,ClientRectangle);}protected override bool IsInputKey(Keys k)=>k==Keys.Space||base.IsInputKey(k);protected override void OnKeyDown(KeyEventArgs e){if(e.KeyCode==Keys.Space||e.KeyCode==Keys.Enter){OnClick(EventArgs.Empty);e.Handled=true;}base.OnKeyDown(e);}}
    sealed class SwatchButton:Control{readonly string? color;bool selected;public bool Selected{get=>selected;set{selected=value;Invalidate();}}public SwatchButton(string? color){this.color=color;SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.Selectable,true);TabStop=true;Cursor=Cursors.Hand;}protected override void OnPaint(PaintEventArgs e){var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;using var b=new SolidBrush(color==null?Panel:ColorTranslator.FromHtml(color));g.FillEllipse(b,3,3,Width-7,Height-7);using var pen=new Pen(Selected?Accent:Color.FromArgb(100,104,105),Selected?2:1);g.DrawEllipse(pen,1,1,Width-3,Height-3);if(color==null)TextRenderer.DrawText(g,"+",Font,ClientRectangle,Ink,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);if(Focused)ControlPaint.DrawFocusRectangle(g,ClientRectangle);}protected override bool IsInputKey(Keys k)=>k==Keys.Space||base.IsInputKey(k);protected override void OnKeyDown(KeyEventArgs e){if(e.KeyCode==Keys.Space||e.KeyCode==Keys.Enter){OnClick(EventArgs.Empty);e.Handled=true;}base.OnKeyDown(e);}}
    sealed class SoftSlider:Control{int value;readonly int max;bool dragging;public event EventHandler? ValueChanged;public int Value{get=>value;set{int v=Math.Clamp(value,0,max);if(v==this.value)return;this.value=v;Invalidate();ValueChanged?.Invoke(this,EventArgs.Empty);}}public SoftSlider(int max){this.max=max;SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.Selectable,true);TabStop=true;Cursor=Cursors.Hand;}protected override void OnPaint(PaintEventArgs e){var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;float x=8+(Width-16)*value/(float)max,y=Height/2f;using var rail=new Pen(Line,4){StartCap=LineCap.Round,EndCap=LineCap.Round};using var fill=new Pen(Enabled?Accent:Muted,4){StartCap=LineCap.Round,EndCap=LineCap.Round};g.DrawLine(rail,8,y,Width-8,y);g.DrawLine(fill,8,y,x,y);using var b=new SolidBrush(Enabled?Accent:Muted);g.FillEllipse(b,x-6,y-6,12,12);if(Focused)ControlPaint.DrawFocusRectangle(g,ClientRectangle);}void At(int x){Value=(int)Math.Round((x-8)*max/(double)Math.Max(1,Width-16));}protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);if(e.Button==MouseButtons.Left){Focus();Capture=true;dragging=true;At(e.X);}}protected override void OnMouseMove(MouseEventArgs e){if(dragging)At(e.X);base.OnMouseMove(e);}protected override void OnMouseUp(MouseEventArgs e){dragging=false;Capture=false;base.OnMouseUp(e);}protected override void OnMouseCaptureChanged(EventArgs e){if(!Capture)dragging=false;base.OnMouseCaptureChanged(e);}protected override bool IsInputKey(Keys key)=>key is Keys.Left or Keys.Right or Keys.Up or Keys.Down or Keys.Home or Keys.End||base.IsInputKey(key);protected override void OnKeyDown(KeyEventArgs e){switch(e.KeyCode){case Keys.Left:case Keys.Down:Value--;break;case Keys.Right:case Keys.Up:Value++;break;case Keys.Home:Value=0;break;case Keys.End:Value=max;break;default:base.OnKeyDown(e);return;}e.Handled=true;}}
}