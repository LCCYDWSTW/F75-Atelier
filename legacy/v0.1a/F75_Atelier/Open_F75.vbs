Option Explicit
Dim sh, fs, base, page, edge, q
Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
base = fs.GetParentFolderName(WScript.ScriptFullName)
page = fs.BuildPath(base, "F75.html")
q = Chr(34)
If Not fs.FileExists(page) Then
  MsgBox "F75.html not found. Extract the entire ZIP first.", 48, "F75 Atelier"
  WScript.Quit 1
End If
edge = sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe")
If Not fs.FileExists(edge) Then edge = sh.ExpandEnvironmentStrings("%ProgramFiles%\Microsoft\Edge\Application\msedge.exe")
If Not fs.FileExists(edge) Then edge = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe")
If fs.FileExists(edge) Then
  sh.Run q & edge & q & " --new-window " & q & page & q, 1, False
Else
  sh.Run q & page & q, 1, False
End If
