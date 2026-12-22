Option Explicit

' Launches the desktop app with no console window at all (hidden process).
Dim fso, shell, folder

Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

folder = fso.GetParentFolderName(WScript.ScriptFullName)

If Not fso.FileExists(fso.BuildPath(folder, "venv\Scripts\pythonw.exe")) Then
    MsgBox "Python environment not found." & vbCrLf & vbCrLf & _
           "Double-click setup.bat once to install the application.", _
           vbExclamation, "2K AI Video Upscaler"
    WScript.Quit 1
End If

If Not fso.FileExists(fso.BuildPath(folder, "gui.py")) Then
    MsgBox "gui.py was not found next to this launcher.", vbExclamation, "2K AI Video Upscaler"
    WScript.Quit 1
End If

' Relative command + working folder: no quoting problems with spaces in the path.
' 0 = hidden window, False = do not wait for the app to close
shell.CurrentDirectory = folder
shell.Run "venv\Scripts\pythonw.exe gui.py", 0, False
