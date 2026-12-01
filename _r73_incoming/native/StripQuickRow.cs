// Additive WinForms presentation component. Keep R6/R7.2 F75QuickFlyout unchanged except host hooks.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Threading.Tasks;
using System.Windows.Forms;
namespace F75.Atelier.Presentation;
public sealed record StripQuickState(bool Online,bool Enabled,int Brightness,string Color,string Effect,bool FirmwareOverride,string Error);
public interface IStripQuickController
{
    StripQuickState StripSnapshot { get; }
    // Route through the same UiAdapter command queue as web. No HID here.
    Task SetStripBrightnessAsync(int brightness); // enabled=true, brightness=0..9
    void OpenStripWeb(); // existing authenticated browser URL + #strip
}
public sealed class StripQuickRow : UserControl
{
    readonly IStripQuickController controller;
    readonly Button open, toggle;
    readonly Label subtitle;
    readonly Panel mark;
    bool busy;
    int lastBrightness=6;
    static readonly Color Bg=Color.FromArgb(34,35,37), Ink=Color.FromArgb(237,240,238), Muted=Color.FromArgb(168,175,174), Accent=Color.FromArgb(133,201,196), PanelBg=Color.FromArgb(47,49,51);
    public StripQuickRow(IStripQuickController controller)
    {
        this.controller=controller??throw new ArgumentNullException(nameof(controller));
        BackColor=Bg; ForeColor=Ink; Dock=DockStyle.Fill; Margin=Padding.Empty; MinimumSize=new Size(0,48); Height=52;
        var grid=new TableLayoutPanel{Dock=DockStyle.Fill,Margin=Padding.Empty,Padding=new Padding(0,4,0,4),ColumnCount=3,RowCount=2,BackColor=Bg};
        grid.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,19));grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));grid.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,70));grid.RowStyles.Add(new RowStyle(SizeType.Percent,55));grid.RowStyles.Add(new RowStyle(SizeType.Percent,45));
        mark=new Panel{Dock=DockStyle.Fill,Margin=new Padding(5,6,6,6),BackColor=Bg};mark.Paint+=(_,e)=>{e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;var s=controller.StripSnapshot;Color c=Color.FromArgb(89,99,96);if(s.Enabled&&s.Brightness>0){try{c=ColorTranslator.FromHtml(s.Color);}catch(ArgumentException){c=Accent;}}using var b=new SolidBrush(c);e.Graphics.FillRectangle(b,0,0,mark.ClientSize.Width,mark.ClientSize.Height);};grid.Controls.Add(mark,0,0);grid.SetRowSpan(mark,2);
        open=new Button{Text="竖条灯  ›",Dock=DockStyle.Fill,FlatStyle=FlatStyle.Flat,BackColor=Bg,ForeColor=Ink,TextAlign=ContentAlignment.MiddleLeft,Margin=Padding.Empty,Padding=Padding.Empty,AccessibleName="打开竖条灯设置"};open.FlatAppearance.BorderSize=0;open.Click+=(_,_)=>controller.OpenStripWeb();grid.Controls.Add(open,1,0);
        subtitle=new Label{Dock=DockStyle.Fill,ForeColor=Muted,TextAlign=ContentAlignment.MiddleLeft,AutoEllipsis=true,Margin=Padding.Empty};grid.Controls.Add(subtitle,1,1);
        toggle=new Button{Dock=DockStyle.Fill,FlatStyle=FlatStyle.Flat,Margin=new Padding(2,5,0,5),BackColor=PanelBg,ForeColor=Accent,AccessibleName="切换竖条自定义灯光"};toggle.FlatAppearance.BorderSize=0;toggle.Click+=async(_,_)=>await ToggleAsync();grid.Controls.Add(toggle,2,0);grid.SetRowSpan(toggle,2);Controls.Add(grid);RefreshSnapshot();
    }
    public void RefreshSnapshot()
    {
        if(IsDisposed)return;var s=controller.StripSnapshot;bool active=s.Enabled&&s.Brightness>0;if(active)lastBrightness=s.Brightness;
        string label=s.Effect switch{"solid"=>"常亮","gradient"=>"渐隐","perKey"=>"逐区配色","breathing"=>"呼吸","rainbow"=>"彩虹","wave"=>"波浪","flow"=>"流水",_=>"自定义"};
        subtitle.Text=!s.Online?"未连接":!string.IsNullOrWhiteSpace(s.Error)?s.Error:s.FirmwareOverride?"固件动画可能覆盖":!s.Enabled?"未启用自定义":!active?"自定义已关闭":$"{label} · {Math.Round(s.Brightness*100d/9)}%";
        toggle.Text=active?"关闭":"开启";toggle.ForeColor=active?Accent:Muted;toggle.Enabled=s.Online&&!busy;mark.Invalidate();
    }
    async Task ToggleAsync()
    {
        var s=controller.StripSnapshot;if(busy||!s.Online)return;busy=true;toggle.Enabled=false;string? error=null;
        try{await controller.SetStripBrightnessAsync(s.Enabled&&s.Brightness>0?0:Math.Clamp(s.Brightness>0?s.Brightness:lastBrightness,1,9));}
        catch(Exception ex){error=ex.Message;}
        finally{busy=false;if(!IsDisposed){RefreshSnapshot();if(error!=null)subtitle.Text=error;}}
    }
}
