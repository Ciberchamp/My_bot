Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\Users\ushav\OneDrive\Desktop\My_bot\ushas-bot-friend"
WshShell.Run """C:\Users\ushav\OneDrive\Desktop\My_bot\ushas-bot-friend\venv\Scripts\pythonw.exe"" -m uvicorn app.main:app --host 127.0.0.1 --port 8000", 0, False
