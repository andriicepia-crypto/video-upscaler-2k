Option Explicit

' Closes the upscaler without opening a console window.
Dim wmi, procs, proc, cmd, killed

On Error Resume Next
Set wmi = GetObject("winmgmts:\\.\root\cimv2")
killed = 0

For Each proc In wmi.ExecQuery("SELECT ProcessId, Name, CommandLine FROM Win32_Process")
    If (LCase(proc.Name) = "pythonw.exe" Or LCase(proc.Name) = "python.exe") Then
        cmd = LCase(proc.CommandLine & "")
        If InStr(cmd, "gui.py") > 0 Then
            proc.Terminate()
            killed = killed + 1
        End If
    End If
Next

If killed > 0 Then
    MsgBox "Upscaler stopped.", vbInformation, "2K AI Video Upscaler"
Else
    MsgBox "No running instance found.", vbInformation, "2K AI Video Upscaler"
End If
