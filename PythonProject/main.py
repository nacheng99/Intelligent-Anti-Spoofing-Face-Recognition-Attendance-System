# D:\anaconda\envs\kaoqinyl\python.exe c:\Users\15385\Desktop\智能系统设计\main.py
from attendance_system import init_db, LoginApp
import tkinter as tk

if __name__ == "__main__":
    # 初始化数据库
    init_db()
    root = tk.Tk()
    app = LoginApp(root)
    root.mainloop()