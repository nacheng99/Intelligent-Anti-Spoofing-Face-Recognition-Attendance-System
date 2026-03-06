# D:\anaconda\envs\kaoqinyl\python.exe c:\Users\15385\Desktop\智能系统设计\attendance_system.py
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, dialog
from datetime import datetime, timedelta
from tkinter import font as tkfont
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import cv2
import face_recognition
import numpy as np
import os
import pickle

DB_NAME = 'attendance.db'
FACE_DATA_FILE = 'face_encodings.pkl'


def init_db():
    with sqlite3.connect('attendance.db') as conn:
        c = conn.cursor()

        # 检查 Salary 表是否已存在，并是否有唯一约束
        c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='Salary'")
        result = c.fetchone()
        if result and "UNIQUE" not in result[0]:
            # 说明 Salary 表存在但缺少唯一约束 —— 执行重建逻辑
            print("检测到 Salary 表缺少唯一约束，正在重建...")
            try:
                c.execute("ALTER TABLE Salary RENAME TO Salary_old")

                c.execute('''
                    CREATE TABLE Salary (
                        salary_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        employee_id TEXT,
                        month TEXT,
                        total_salary REAL,
                        FOREIGN KEY (employee_id) REFERENCES Employee(employee_id),
                        UNIQUE (employee_id, month)
                    )
                ''')

                c.execute('''
                    INSERT INTO Salary (employee_id, month, total_salary)
                    SELECT employee_id, month, MAX(total_salary)
                    FROM Salary_old
                    GROUP BY employee_id, month
                ''')

                # 可选：删除旧表
                # c.execute("DROP TABLE Salary_old")

                print("Salary 表重建完成，重复记录已清理。")
            except Exception as e:
                print("Salary 表重建失败：", e)

        # 以下是其他表的初始化
        c.execute('''
            CREATE TABLE IF NOT EXISTS Users (
                username TEXT PRIMARY KEY,
                password TEXT,
                user_type TEXT
            )
        ''')

        c.execute('''
            CREATE TABLE IF NOT EXISTS Employee (
                employee_id TEXT PRIMARY KEY,
                name TEXT,
                age INTEGER,
                wage_level INTEGER,
                health_status INTEGER,
                addr TEXT,
                phone TEXT
            )
        ''')

        c.execute('''
            CREATE TABLE IF NOT EXISTS Attendance (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id TEXT,
                location TEXT,
                check_in_time DATETIME,
                check_out_time DATETIME,
                FOREIGN KEY (employee_id) REFERENCES Employee(employee_id),
                FOREIGN KEY (location) REFERENCES Location(location_id)
            )
        ''')

        c.execute('''
            CREATE TABLE IF NOT EXISTS Salary (
                salary_id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id TEXT,
                month TEXT,
                total_salary REAL,
                FOREIGN KEY (employee_id) REFERENCES Employee(employee_id),
                UNIQUE (employee_id, month)
            )
        ''')

        c.execute('''
            CREATE TABLE IF NOT EXISTS Location (
                location_id TEXT PRIMARY KEY,
                location_name TEXT,
                hourly_rate REAL
            )
        ''')

        try:
            c.execute('INSERT INTO Users VALUES ("admin", "admin123", "manager")')
            c.execute('INSERT INTO Users VALUES ("admin2", "admin456", "manager")')  #  新管理员
        except sqlite3.IntegrityError:
            pass

        conn.commit()


class LoginApp:
    def __init__(self, root):
        self.root = root
        self.root.title("考勤系统-登录")
        self.root.geometry("400x420")
        self.root.resizable(False, False)
        self.root.configure(bg="#f0f2f5")

        # 自定义字体
        self.title_font = tkfont.Font(family="Microsoft YaHei", size=16, weight="bold")
        self.label_font = tkfont.Font(family="Microsoft YaHei", size=10)
        self.button_font = tkfont.Font(family="Microsoft YaHei", size=10, weight="bold")
        self.link_font = tkfont.Font(family="Microsoft YaHei", size=9, underline=True)

        self.create_login_widgets()

    def create_login_widgets(self):
        # 主容器
        main_frame = tk.Frame(self.root, bg="#f0f2f5", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_label = tk.Label(
            main_frame,
            text="欢迎登录",
            font=self.title_font,
            bg="#f0f2f5",
            fg="#2c3e50"
        )
        title_label.pack(pady=(0, 20))

        # 输入框容器
        form_frame = tk.Frame(main_frame, bg="#ffffff", padx=20, pady=20)
        form_frame.pack(fill=tk.X)

        # 用户名输入
        username_frame = tk.Frame(form_frame, bg="#ffffff")
        username_frame.pack(fill=tk.X, pady=5)

        tk.Label(
            username_frame,
            text="用户名",
            font=self.label_font,
            bg="#ffffff",
            fg="#7f8c8d"
        ).pack(anchor=tk.W)

        self.username_entry = ttk.Entry(
            username_frame,
            font=self.label_font
        )
        self.username_entry.pack(fill=tk.X, ipady=5)

        # 密码输入
        password_frame = tk.Frame(form_frame, bg="#ffffff")
        password_frame.pack(fill=tk.X, pady=5)

        tk.Label(
            password_frame,
            text="密码",
            font=self.label_font,
            bg="#ffffff",
            fg="#7f8c8d"
        ).pack(anchor=tk.W)

        # 创建容器用于放置密码输入框和眼睛按钮
        password_container = tk.Frame(password_frame, bg="#ffffff")
        password_container.pack(fill=tk.X)

        self.password_entry = ttk.Entry(
            password_container,
            show="*",  # 默认显示为星号
            font=self.label_font
        )
        self.password_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)

        # 眼睛按钮（使用Label模拟按钮）
        self.eye_button = tk.Label(
            password_container,
            text="👁",  # 眼睛emoji
            font=("Arial", 12),
            bg="#ffffff",
            fg="#7f8c8d",
            cursor="hand2"  # 鼠标悬停时显示手型
        )
        self.eye_button.pack(side=tk.RIGHT, padx=5)
        self.eye_button.bind("<Button-1>", self.toggle_password_visibility)

        # 添加状态变量记录当前是否显示密码
        self.password_visible = False

        # 登录按钮
        login_button = tk.Button(
            main_frame,
            text="登 录",
            command=self.login,
            bg="#3498db",
            fg="white",
            activebackground="#2980b9",
            activeforeground="white",
            font=self.button_font,
            borderwidth=0,
            relief=tk.FLAT,
            padx=20,
            pady=8
        )
        login_button.pack(pady=(20, 10), fill=tk.X)

        # 忘记密码按钮
        forgot_button = tk.Button(
            main_frame,
            text="忘记密码",
            command=self.forgot_password,
            bg="#f0f2f5",
            fg="#7f8c8d",
            activebackground="#e0e5e9",
            activeforeground="#7f8c8d",
            font=self.link_font,
            borderwidth=0,
            relief=tk.FLAT,
            cursor="hand2"
        )
        forgot_button.pack(pady=(0, 10))

        # 底部信息
        footer_frame = tk.Frame(main_frame, bg="#f0f2f5")
        footer_frame.pack(fill=tk.X, pady=(10, 0))

        tk.Label(
            footer_frame,
            text="© 2025 考勤系统",
            font=("Microsoft YaHei", 8),
            bg="#f0f2f5",
            fg="#95a5a6"
        ).pack(side=tk.RIGHT)

    def toggle_password_visibility(self, event):
        """切换密码可见性"""
        if self.password_visible:
            self.password_entry.config(show="*")
            self.eye_button.config(fg="#7f8c8d")  # 灰色表示隐藏
            self.password_visible = False
        else:
            self.password_entry.config(show="")
            self.eye_button.config(fg="#3498db")  # 蓝色表示显示
            self.password_visible = True

    def forgot_password(self):
        # 忘记密码功能
        messagebox.showinfo("忘记密码", "请联系系统管理员重置密码\n邮箱: 2214097@stu.ahu.edu.cn")

    def login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()

        # 验证用户名和密码
        conn = sqlite3.connect('attendance.db')
        c = conn.cursor()
        c.execute('SELECT user_type FROM Users WHERE username = ? AND password = ?', (username, password))
        user = c.fetchone()
        conn.close()

        if user:
            user_type = user[0]
            self.root.destroy()
            root = tk.Tk()
            if user_type == 'manager':
                app = ManagerApp(root)
            else:
                app = EmployeeApp(root, username)
            root.mainloop()
        else:
            messagebox.showerror("错误", "用户名或密码错误！")


class ManagerApp:
    def __init__(self, root):

        self.root = root
        self.root.title("考勤管理系统 - 管理员")
        self.root.geometry("1000x700")
        self.root.configure(bg="#f5f5f5")

        # 自定义字体
        self.title_font = tkfont.Font(family="Microsoft YaHei", size=18, weight="bold")
        self.card_title_font = tkfont.Font(family="Microsoft YaHei", size=12, weight="bold")
        self.button_font = tkfont.Font(family="Microsoft YaHei", size=10)
        self.create_widgets()

    def create_widgets(self):
        # 顶部标题栏
        header_frame = tk.Frame(self.root, bg="#2c3e50", height=60)
        header_frame.pack(fill=tk.X)

        tk.Label(
            header_frame,
            text="考勤管理系统",
            font=self.title_font,
            bg="#2c3e50",
            fg="white"
        ).pack(side=tk.LEFT, padx=20)

        # 用户信息显示在右侧
        user_frame = tk.Frame(header_frame, bg="#2c3e50")
        user_frame.pack(side=tk.RIGHT, padx=20)

        tk.Label(
            user_frame,
            text="管理员",
            font=self.button_font,
            bg="#2c3e50",
            fg="white"
        ).pack(side=tk.RIGHT, padx=5)

        # 主内容区域
        main_frame = tk.Frame(self.root, bg="#f5f5f5", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 第一行卡片
        row1_frame = tk.Frame(main_frame, bg="#f5f5f5")
        row1_frame.pack(fill=tk.X, pady=(0, 20))

        # 员工管理卡片
        self.create_card(
            row1_frame,
            "员工管理",
            ["添加员工", "删除员工", "查看员工", "修改信息"],
            [self.add_employee, self.delete_employee, self.show_employee_info, self.edit_employee, lambda: None,
             lambda: None],
            "#3498db"
        )

        # 工资管理卡片
        self.create_card(
            row1_frame,
            "工资管理",
            ["查看员工工资"],
            [self.view_salary_report, lambda: None, lambda: None],
            "#e74c3c"
        )

        # 第二行卡片
        row2_frame = tk.Frame(main_frame, bg="#f5f5f5")
        row2_frame.pack(fill=tk.X, pady=(0, 20))

        # 考勤管理卡片
        self.create_card(
            row2_frame,
            "考勤管理",
            ["考勤记录"],
            [self.show_attendance_records, lambda: None, lambda: None],  # 示例，可替换为实际函数
            "#2ecc71"
        )

        # 系统设置卡片
        self.create_card(
            row2_frame,
            "系统设置",
            ["位置管理"],
            [self.manage_locations, lambda: None, lambda: None],  # 示例，可替换为实际函数
            "#9b59b6"
        )

        # 底部状态栏
        status_frame = tk.Frame(self.root, bg="#ecf0f1", height=30)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_label = tk.Label(
            status_frame,
            text="就绪",
            font=("Microsoft YaHei", 9),
            bg="#ecf0f1",
            fg="#7f8c8d"
        )
        self.status_label.pack(side=tk.LEFT, padx=10)

        tk.Label(
            status_frame,
            text="© 2025 考勤管理系统",
            font=("Microsoft YaHei", 9),
            bg="#ecf0f1",
            fg="#7f8c8d"
        ).pack(side=tk.RIGHT, padx=10)

    def create_card(self, parent, title, buttons, commands, color):
        """创建卡片式布局"""
        card_frame = tk.Frame(
            parent,
            bg="white",
            relief=tk.RAISED,
            borderwidth=1,
            padx=10,
            pady=10
        )
        card_frame.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=10)

        # 卡片标题
        title_frame = tk.Frame(card_frame, bg=color)
        title_frame.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            title_frame,
            text=title,
            font=self.card_title_font,
            bg=color,
            fg="white",
            padx=10,
            pady=5
        ).pack()

        # 卡片内容 - 按钮
        for btn_text, cmd in zip(buttons, commands):
            btn = tk.Button(
                card_frame,
                text=btn_text,
                command=cmd,
                font=self.button_font,
                bg="white",
                fg="#2c3e50",
                activebackground="#ecf0f1",
                activeforeground="#2c3e50",
                relief=tk.FLAT,
                padx=10,
                pady=5,
                bd=0,
                highlightthickness=0
            )
            btn.pack(fill=tk.X, pady=3)
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg="#ecf0f1"))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg="white"))

    def edit_employee(self):
        """修改员工信息功能"""
        # 第一步：选择要修改的员工
        employee_id = simpledialog.askstring("修改员工", "输入要修改的员工ID:")
        if not employee_id:
            return

        # 从数据库获取当前信息
        with sqlite3.connect(DB_NAME) as conn:
            c = conn.cursor()
            c.execute('SELECT * FROM Employee WHERE employee_id = ?', (employee_id,))
            employee_data = c.fetchone()

        if not employee_data:
            messagebox.showerror("错误", "员工不存在！")
            return

        # 第二步：创建修改对话框
        edit_dialog = tk.Toplevel()
        edit_dialog.title("修改员工信息")

        # 显示原始数据（不可修改ID）
        fields = ["员工ID（不可修改）", "姓名", "年龄", "工资级别", "身体状况", "地址", "电话"]
        entries = []

        for i, (field, value) in enumerate(zip(fields, employee_data)):
            ttk.Label(edit_dialog, text=field).grid(row=i, column=0, padx=5, pady=5)
            entry = ttk.Entry(edit_dialog)
            entry.insert(0, value)
            if field.startswith("员工ID"):
                entry.config(state='readonly')  # 禁止修改ID
            entry.grid(row=i, column=1, padx=5, pady=5)
            entries.append(entry)

        # 添加密码修改字段
        ttk.Label(edit_dialog, text="新密码（留空不修改）").grid(row=len(fields), column=0, padx=5, pady=5)
        password_entry = ttk.Entry(edit_dialog, show="*")
        password_entry.grid(row=len(fields), column=1, padx=5, pady=5)
        entries.append(password_entry)

        # 添加电话输入验证
        def validate_phone(new_val):
            return new_val.isdigit() and len(new_val) <= 11

        vcmd = (edit_dialog.register(validate_phone), '%P')
        phone_entry = entries[6]  # 电话是第5个字段
        phone_entry.config(validate="key", validatecommand=vcmd)

        def on_phone_focus_out(event):
            if len(phone_entry.get()) != 11:
                messagebox.showwarning("输入错误", "电话号码必须是11位数字！")
                phone_entry.focus_set()

        # phone_entry.bind("<FocusOut>", on_phone_focus_out)

        # 第三步：提交修改
        def update_employee():
            new_name = entries[1].get().strip()
            new_age = entries[2].get().strip()
            new_wage_level = entries[3].get().strip()

            new_password = entries[7].get().strip()
            new_healthstatus = entries[4].get().strip()
            new_addr = entries[5].get().strip()
            new_phone = entries[6].get().strip()

            # 添加身体状况字段验证
            def validate_health(new_val):
                # 允许空值（删除时）、负号、数字
                if new_val == "":
                    return True
                # 允许输入负号开头
                if new_val == "-":
                    return True
                # 允许输入完整值：-1, 0, 1
                if new_val in ["-1", "0", "1"]:
                    return True
                # 允许删除操作（部分删除）
                if new_val in ["-", "1", "0"]:
                    return True
                return False

            vcmd_health = (edit_dialog.register(validate_health), '%P')
            health_entry = entries[4]  # 身体状况字段索引为4
            health_entry.config(validate="key", validatecommand=vcmd_health)

            # # 添加身体状况字段焦点离开验证
            # def on_health_focus_out(event):
            #     value = health_entry.get()
            #     if value not in ["-1", "0", "1"]:
            #         messagebox.showwarning("输入错误", "身体状况只能是-1、0或1！")
            #         health_entry.focus_set()

            # 验证姓名是否为非空
            if not new_name:
                messagebox.showerror("错误", "姓名不能为空！")
                return

            # 验证年龄是否为正整数
            try:
                new_age = int(new_age)
                if new_age < 18 or new_age > 65:
                    raise ValueError
            except ValueError:
                messagebox.showerror("错误", "员工必须在法定工作年龄18-65岁！")
                return

            # 验证工资等级是否为1、2或3
            if new_wage_level not in ['1', '2', '3']:
                messagebox.showerror("错误", "工资等级只能是1、2或3！")
                return

            # 验证健康状况是否为0、1或-1
            if new_healthstatus not in ['-1', '0', '1']:
                messagebox.showerror("错误", "身体状况级只能是-1、0或1！")
                return

            # 验证地址是否为空
            if not new_addr:
                messagebox.showerror("错误", "地址不能为空！")
                return

            # 验证电话号码是否为11位数字
            if not validate_phone(new_phone):
                messagebox.showerror("错误", "电话号码必须是11位数字！")
                return

            try:
                with sqlite3.connect(DB_NAME) as conn:
                    c = conn.cursor()
                    # 更新Employee表
                    c.execute('''UPDATE Employee SET 
                                        name = ?, 
                                        age = ?, 
                                        wage_level = ?, 
                                        health_status = ?,   -- ✅ 正确字段名
                                        addr = ?,         -- ✅ 正确字段名
                                        phone = ?
                                        WHERE employee_id = ?''',
                              (new_name, new_age, new_wage_level, new_healthstatus, new_addr, new_phone, employee_id))

                    # 如果密码不为空，更新Users表
                    if new_password:
                        c.execute('UPDATE Users SET password = ? WHERE username = ?',
                                  (new_password, employee_id))

                    conn.commit()
                messagebox.showinfo("成功", "员工信息已更新！")
                edit_dialog.destroy()
            except Exception as e:
                messagebox.showerror("错误", f"更新失败: {str(e)}")

        ttk.Button(edit_dialog, text="提交修改", command=update_employee).grid(row=len(fields) + 1, columnspan=2,
                                                                               pady=10)

    def show_employee_info(self):
        # 创建一个新的窗口来显示员工信息
        info_window = tk.Toplevel()
        info_window.title("员工信息表")
        info_window.geometry("800x500")

        # 创建 Treeview 组件
        tree_frame = ttk.Frame(info_window)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        columns = ("ID", "姓名", "年龄", "工资级别", "身体状况", "地址", "电话")
        tree = ttk.Treeview(tree_frame, columns=columns, show="headings")

        # 设置列标题
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=100)

        # 添加滚动条
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        tree.pack(fill=tk.BOTH, expand=True)

        # 加载员工数据
        with sqlite3.connect('attendance.db') as conn:
            c = conn.cursor()
            c.execute('SELECT employee_id, name, age, wage_level, health_status, addr ,phone FROM Employee')
            rows = c.fetchall()

        # 插入数据到表格
        for row in rows:
            tree.insert("", tk.END, values=row)

        # 添加一个按钮来刷新数据

        ttk.Button(info_window, text="刷新", command=lambda: self.refresh_employee_info(tree)).pack(pady=10)

    def refresh_employee_info(self, tree):
        # 清空表格
        for item in tree.get_children():
            tree.delete(item)

        # 重新加载员工数据
        with sqlite3.connect('attendance.db') as conn:
            c = conn.cursor()
            c.execute('SELECT employee_id, name, age, wage_level, healthstatus, addr, phone FROM Employee')
            rows = c.fetchall()

        # 插入数据到表格
        for row in rows:
            tree.insert("", tk.END, values=row)

    def add_employee(self):
        dialog = tk.Toplevel()
        dialog.title("添加员工")
        # 移除密码字段
        fields = ["员工ID", "姓名", "年龄", "工资级别", "身体状况", "地址", "电话"]  # 修改处
        entries = []

        for i, field in enumerate(fields):
            ttk.Label(dialog, text=field).grid(row=i, column=0, padx=5, pady=5)
            entry = ttk.Entry(dialog)
            entry.grid(row=i, column=1, padx=5, pady=5)
            entries.append(entry)

        ttk.Button(dialog, text="录入面部信息", command=lambda: self.capture_face(dialog, entries)).grid(
            row=len(fields), column=0, pady=10)
        ttk.Button(dialog, text="提交", command=lambda: self.submit_employee(dialog, entries)).grid(row=len(fields),
                                                                                                    column=1, pady=10)

    def capture_face(self, dialog, entries):
        # 获取所有字段的值
        employee_id = entries[0].get().strip()
        name = entries[1].get().strip()
        age = entries[2].get().strip()
        wage_level = entries[3].get().strip()
        health_status = entries[4].get().strip()
        addr = entries[5].get().strip()
        phone = entries[6].get().strip()

        # 检查必填字段
        if not employee_id or not name:
            messagebox.showerror("错误", "请输入员工ID、姓名和密码！")
            return

        # 捕获面部图像
        cap = cv2.VideoCapture(0)
        messagebox.showinfo("提示", "请对准摄像头录入面部信息")
        frame = None

        while True:
            ret, img = cap.read()
            if not ret:
                break
            cv2.imshow('按空格录入面部信息', img)
            key = cv2.waitKey(1) & 0xFF
            if key == 32:  # 空格
                frame = img.copy()
                break
            elif key == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()

        if frame is None:
            messagebox.showerror("错误", "未捕捉到图像！")
            return

        # 人脸检测与编码提取
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb)
        if not face_locations:
            messagebox.showerror("错误", "未检测到人脸，请重新拍照")
            return

        encodings = face_recognition.face_encodings(rgb, known_face_locations=face_locations)
        if not encodings:
            messagebox.showerror("错误", "未能提取人脸特征，请重试")
            return

        encoding = encodings[0]

        # 插入数据库时使用固定密码
        with sqlite3.connect(DB_NAME) as conn:
            c = conn.cursor()
            try:
                # 插入Employee表
                employee_data = [e.get().strip() for e in entries]
                c.execute(
                    'INSERT INTO Employee (employee_id, name, age, wage_level, health_status, addr,phone) VALUES (?, ?, ?, ?, ?, ?, ?)',
                    employee_data)
                # 自动设置密码为1234567
                c.execute('INSERT INTO Users (username, password, user_type) VALUES (?, ?, "employee")',
                          (employee_id, "1234567"))  # 关键修改
                conn.commit()
            except sqlite3.IntegrityError as e:
                messagebox.showerror("错误", f"添加失败: {str(e)}")
                return

            # 保存编码
            if os.path.exists(FACE_DATA_FILE):
                data = pickle.load(open(FACE_DATA_FILE, 'rb'))
            else:
                data = {}
            data[employee_id] = encoding.tobytes()
            with open(FACE_DATA_FILE, 'wb') as f:
                pickle.dump(data, f)

            messagebox.showinfo("成功", "注册成功！")
            dialog.destroy()

        ttk.Button(dialog, text="拍照并注册", command=self.capture_face).pack(pady=10)

    def submit_employee(self, dialog, entries):
        # 获取输入值
        employee_id = entries[0].get().strip()
        name = entries[1].get().strip()
        age = entries[2].get().strip()
        wage_level = entries[3].get().strip()
        health_status = entries[4].get().strip()
        addr = entries[5].get().strip()
        phone = entries[6].get().strip()

        if not employee_id or not employee_id.isdigit() or len(employee_id) != 4:
            messagebox.showerror("错误", "员工ID必须是4位数字！")
            return

        # 验证姓名是否为非空
        if not name:
            messagebox.showerror("错误", "姓名不能为空！")
            return

        # 验证年龄是否为数字
        try:
            age = int(age)
            if age < 18 or age > 65:
                raise ValueError
        except ValueError:
            messagebox.showerror("错误", "员工必须在法定工作年龄18-65岁！")
            return

        # 验证工资等级是否为1、2或3
        if wage_level not in ['1', '2', '3']:
            messagebox.showerror("错误", "工资等级只能是1、2或3！")
            return

        # 验证健康状况是否为0、1或-1
        if health_status not in ['-1', '0', '1']:
            messagebox.showerror("错误", "健康状况级只能是-1、0或1！")
            return

            # 验证地址是否为空
        if not addr:
            messagebox.showerror("错误", "地址不能为空！")
            return

        # 验证电话号码是否为11位数字
        if not phone.isdigit() or len(phone) != 11:
            messagebox.showerror("错误", "电话号码必须是11位数字！")
            return

        try:
            with sqlite3.connect(DB_NAME) as conn:
                c = conn.cursor()
                # 插入Employee表
                employee_data = [employee_id, name, age, wage_level, health_status, addr, phone]
                c.execute('INSERT INTO Employee VALUES (?, ?, ?, ?, ?,?,?)', employee_data)
                # 检查用户表中是否已存在该员工ID
                c.execute('SELECT username FROM Users WHERE username = ?', (employee_id,))
                if c.fetchone():
                    raise sqlite3.IntegrityError("员工ID已存在！")

                # 自动设置密码
                c.execute('INSERT INTO Users VALUES (?, ?, "employee")', (employee_id, "1234567"))
                conn.commit()
                messagebox.showinfo("成功", "员工添加成功！")
                dialog.destroy()
        except sqlite3.IntegrityError as e:
            messagebox.showerror("错误", str(e))

    def delete_employee(self):
        employee_id = simpledialog.askstring("删除员工", "输入要删除的员工ID:")
        if not employee_id:
            return

        confirm = messagebox.askyesno("确认删除", f"是否确认删除员工 {employee_id} 及其所有相关数据？")
        if not confirm:
            return

        try:
            with sqlite3.connect(DB_NAME) as conn:
                c = conn.cursor()

                # 删除考勤记录
                c.execute('DELETE FROM Attendance WHERE employee_id = ?', (employee_id,))
                
                # 删除工资记录
                c.execute('DELETE FROM Salary WHERE employee_id = ?', (employee_id,))

                # 删除用户登录信息
                c.execute('DELETE FROM Users WHERE username = ?', (employee_id,))

                # 删除员工信息
                c.execute('DELETE FROM Employee WHERE employee_id = ?', (employee_id,))

                conn.commit()

                # 删除面部识别数据
                if os.path.exists(FACE_DATA_FILE):
                    data = pickle.load(open(FACE_DATA_FILE, 'rb'))
                    if employee_id in data:
                        del data[employee_id]
                        with open(FACE_DATA_FILE, 'wb') as f:
                            pickle.dump(data, f)

            messagebox.showinfo("成功", f"员工 {employee_id} 及其所有关联数据已删除！")

        except Exception as e:
            messagebox.showerror("错误", f"删除失败：{e}")

    def view_salary_report(self):
        dlg = tk.Toplevel()
        dlg.title("员工月工资总览")
        dlg.geometry("800x400")

        columns = ("员工ID", "姓名", "月份", "月工资", "操作")
        tree = ttk.Treeview(dlg, columns=columns, show="headings")
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, anchor="center", width=120 if col != "操作" else 80)
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()

            # 所有月份记录（含未计算工资的）
            cursor.execute('''
                SELECT DISTINCT a.employee_id, e.name, substr(a.check_in_time, 1, 7) as month
                FROM Attendance a
                JOIN Employee e ON a.employee_id = e.employee_id
            ''')
            records = cursor.fetchall()

            if not records:
                tree.insert("", tk.END, values=("无记录", "", "", "", ""))
                return

        for employee_id, name, month in records:
            # 查询工资等级
            cursor.execute('SELECT wage_level FROM Employee WHERE employee_id = ?', (employee_id,))
            wage_level_result = cursor.fetchone()
            wage_level = wage_level_result[0] if wage_level_result else 1

            # 计算该月工资
            start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
            next_month = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1)

            cursor.execute('''
                SELECT a.check_in_time, a.check_out_time, l.hourly_rate
                FROM Attendance a
                JOIN Location l ON a.location = l.location_id
                WHERE a.employee_id = ? AND a.check_in_time BETWEEN ? AND ?
            ''', (employee_id, start_date.strftime("%Y-%m-%d"), next_month.strftime("%Y-%m-%d")))
            rows = cursor.fetchall()

            total_salary = 0
            for r in rows:
                check_in = datetime.strptime(r[0], "%Y-%m-%d %H:%M:%S")
                check_out = datetime.strptime(r[1], "%Y-%m-%d %H:%M:%S") if r[1] else None
                if not check_out:
                    continue
                hours = (check_out - check_in).total_seconds() / 3600
                total_salary += hours * r[2] * wage_level  # ✅ 加上工资等级

            # 写入 Salary 表
            cursor.execute('''
                INSERT OR IGNORE INTO Salary (employee_id, month, total_salary)
                VALUES (?, ?, ?)
            ''', (employee_id, month, total_salary))

            cursor.execute('''
                UPDATE Salary
                SET total_salary = ?
                WHERE employee_id = ? AND month = ?
            ''', (total_salary, employee_id, month))

            tree.insert("", tk.END, values=(employee_id, name, month, f"{total_salary:.2f}", "查看"))
            
        # 绑定点击事件，查看周工资
        def on_tree_click(event):
            region = tree.identify("region", event.x, event.y)
            if region != "cell":
                return
            col = tree.identify_column(event.x)
            row_id = tree.identify_row(event.y)
            if not row_id or col != '#5':
                return
            values = tree.item(row_id, "values")
            if len(values) >= 4:
                employee_id = values[0]
                month = values[2]
                self.view_weekly_salary(employee_id, month)

        tree.bind("<Button-1>", on_tree_click)

    def view_weekly_salary(self, employee_id, month):
        try:
            start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("错误", "月份格式应为 YYYY-MM")
            return

        next_month = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1)

        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT a.check_in_time, a.check_out_time, l.hourly_rate
                FROM Attendance a
                JOIN Location l ON a.location = l.location_id
                WHERE a.employee_id = ? AND a.check_in_time BETWEEN ? AND ?
            ''', (employee_id, start_date.strftime("%Y-%m-%d"), next_month.strftime("%Y-%m-%d")))
            records = cursor.fetchall()

        if not records:
            messagebox.showinfo("提示", f"{month} 无考勤记录")
            return

        weekly_salary = {}
        total_salary = 0
        for r in records:
            check_in = datetime.strptime(r[0], "%Y-%m-%d %H:%M:%S")
            check_out = datetime.strptime(r[1], "%Y-%m-%d %H:%M:%S") if r[1] else None
            if not check_out:
                continue
            hours = (check_out - check_in).total_seconds() / 3600
            week = (check_in - timedelta(days=check_in.weekday())).date()
            weekly_salary.setdefault(week, 0)
            weekly_salary[week] += hours * r[2]
            total_salary += hours * r[2]

        win = tk.Toplevel()
        win.title(f"{employee_id} - {month} 周工资明细")
        win.geometry("600x400")

        ttk.Label(win, text=f"员工 ID: {employee_id} | 月份: {month}", font=("Arial", 12)).pack(pady=5)

        tree = ttk.Treeview(win, columns=("week", "salary"), show="headings")
        tree.heading("week", text="周起始日")
        tree.heading("salary", text="工资（元）")
        tree.column("week", width=150, anchor="center")
        tree.column("salary", width=120, anchor="center")
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        for week_start, salary in sorted(weekly_salary.items()):
            tree.insert("", tk.END, values=(week_start.strftime("%Y-%m-%d"), f"{salary:.2f}"))

        def print_slip():
            slip_id = f"{employee_id}-{month.replace('-', '')}-{datetime.now().strftime('%H%M%S')}"
            time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            text = f"工资单号：{slip_id}\n员工ID：{employee_id}\n月份：{month}\n月工资：{total_salary:.2f} 元\n打印时间：{time_now}\n支付状态：已支付\n"
            text += "-" * 40 + "\n周起始日\t\t周工资（元）\n"
            for w, s in sorted(weekly_salary.items()):
                text += f"{w.strftime('%Y-%m-%d')}\t{s:.2f}\n"
            text += "-" * 40

            top = tk.Toplevel()
            top.title("工资单预览")
            top.geometry("500x400")
            text_box = tk.Text(top, font=("Consolas", 10))
            text_box.insert(tk.END, text)
            text_box.pack(fill=tk.BOTH, expand=True)
            ttk.Button(top, text="关闭", command=top.destroy).pack(pady=5)

        ttk.Button(win, text="打印工资单", command=print_slip).pack(pady=5)
        ttk.Button(win, text="关闭", command=win.destroy).pack()

    def show_attendance_records(self):
        """查看考勤记录（完整版）"""
        # 创建查询窗口
        records_window = tk.Toplevel(self.root)
        records_window.title("考勤记录查询")
        records_window.geometry("1200x600")

        # ================= 查询条件区域 =================
        filter_frame = ttk.Frame(records_window)
        filter_frame.pack(fill=tk.X, padx=10, pady=10, anchor=tk.N)

        # 员工ID筛选
        ttk.Label(filter_frame, text="员工ID:").grid(row=0, column=0, padx=5, sticky=tk.W)
        self.employee_id_filter = ttk.Entry(filter_frame, width=15)
        self.employee_id_filter.grid(row=0, column=1, padx=5, sticky=tk.W)

        # 日期范围筛选
        ttk.Label(filter_frame, text="开始日期:").grid(row=0, column=2, padx=5, sticky=tk.W)
        self.start_date = ttk.Entry(filter_frame, width=12)
        self.start_date.grid(row=0, column=3, padx=5, sticky=tk.W)
        self.start_date.insert(0, datetime.now().strftime("%Y-%m-%d"))

        ttk.Label(filter_frame, text="结束日期:").grid(row=0, column=4, padx=5, sticky=tk.W)
        self.end_date = ttk.Entry(filter_frame, width=12)
        self.end_date.grid(row=0, column=5, padx=5, sticky=tk.W)
        self.end_date.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # 查询按钮
        ttk.Button(filter_frame, text="查询",
                   command=lambda: self.load_records(tree)).grid(row=0, column=6, padx=10)

        # 导出按钮
        ttk.Button(filter_frame, text="导出Excel",
                   command=lambda: self.export_to_excel(tree)).grid(row=0, column=7, padx=5)

        # ================= 数据表格区域 =================
        table_frame = ttk.Frame(records_window)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 创建Treeview表格
        columns = ("employee_id", "name", "check_in", "check_out", "location", "duration")
        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=20,
            selectmode="browse"
        )

        # 设置列标题和格式
        col_config = [
            ("employee_id", "员工ID", 120),
            ("name", "姓名", 120),
            ("check_in", "进入时间", 180),
            ("check_out", "离开时间", 180),
            ("location", "位置编号", 100),
            ("duration", "工作时长", 100)
        ]

        for col_id, col_text, width in col_config:
            tree.heading(col_id, text=col_text)
            tree.column(col_id, width=width, anchor="center")

        # 添加滚动条
        scroll_y = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        scroll_x = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        # 布局组件
        tree.grid(row=0, column=0, sticky=tk.NSEW)
        scroll_y.grid(row=0, column=1, sticky=tk.NS)
        scroll_x.grid(row=1, column=0, sticky=tk.EW)

        # 设置表格区域自动扩展
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        # ================= 数据加载 =================
        self.load_records(tree)

        # 绑定双击事件
        tree.bind("<Double-1>", lambda e: self.show_record_detail(tree))

    def load_records(self, tree):
        """加载考勤记录数据"""
        # 清空现有数据
        for item in tree.get_children():
            tree.delete(item)

        # 获取筛选条件
        employee_id = self.employee_id_filter.get().strip()
        start_date = self.start_date.get().strip()
        end_date = self.end_date.get().strip()

        # 构建查询条件
        conditions = []
        params = []

        # 员工ID筛选
        if employee_id:
            conditions.append("a.employee_id LIKE ?")
            params.append(f"%{employee_id}%")

        # 日期范围筛选
        try:
            if start_date:
                datetime.strptime(start_date, "%Y-%m-%d")
            if end_date:
                datetime.strptime(end_date, "%Y-%m-%d")

            date_condition = []
            if start_date:
                date_condition.append("DATE(a.check_in_time) >= ?")
                params.append(start_date)
            if end_date:
                date_condition.append("DATE(a.check_in_time) <= ?")
                params.append(end_date)

            if date_condition:
                conditions.append(" AND ".join(date_condition))

        except ValueError:
            messagebox.showerror("日期错误", "日期格式应为YYYY-MM-DD")
            return

        # 构建SQL查询
        base_query = """
            SELECT 
                a.employee_id, 
                e.name, 
                a.check_in_time, 
                a.check_out_time, 
                a.location,
                ROUND((JULIANDAY(a.check_out_time) - JULIANDAY(a.check_in_time)) * 24, 1) AS duration
            FROM Attendance a
            JOIN Employee e ON a.employee_id = e.employee_id
        """
        # 在适当的位置添加WHERE子句
        if conditions:
            base_query += " WHERE " + " AND ".join(conditions)

        # 添加排序
        base_query += " ORDER BY a.check_in_time DESC"

        # 执行查询
        try:
            with sqlite3.connect(DB_NAME) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(base_query, params)
                records = cursor.fetchall()

                if not records:
                    tree.insert("", "end", values=("无相关记录", "", "", "", "", ""))
                    return

                for record in records:
                    # 格式化时间显示
                    check_in = datetime.strptime(record["check_in_time"], "%Y-%m-%d %H:%M:%S").strftime(
                        "%Y-%m-%d %H:%M") if record["check_in_time"] else ""
                    check_out = datetime.strptime(record["check_out_time"], "%Y-%m-%d %H:%M:%S").strftime(
                        "%Y-%m-%d %H:%M") if record["check_out_time"] else "未打卡"

                    # 工作时长显示
                    duration = f"{record['duration']:.1f} 小时" if record["check_out_time"] else "未完成"

                    tree.insert("", "end", values=(
                        record["employee_id"],
                        record["name"],
                        check_in,
                        check_out,
                        record["location"],
                        duration
                    ))

        except sqlite3.Error as e:
            messagebox.showerror("数据库错误", f"查询失败: {str(e)}")
        except Exception as e:
            messagebox.showerror("错误", f"发生未知错误: {str(e)}")

    def export_to_excel(self, tree):
        """导出到Excel文件"""
        items = tree.get_children()
        if not items:
            messagebox.showwarning("无数据", "没有可导出的数据")
            return

        data = []
        columns = ["员工ID", "姓名", "进入时间", "离开时间", "位置", "工作时长"]

        for item in items:
            values = tree.item(item)["values"]
            data.append(dict(zip(columns, values)))

        try:
            df = pd.DataFrame(data)
            df.to_excel("考勤记录.xlsx", index=False)
            messagebox.showinfo("导出成功", "数据已保存到 考勤记录.xlsx")
        except Exception as e:
            messagebox.showerror("导出失败", f"无法创建文件: {str(e)}")

    def show_record_detail(self, tree):
        """显示详细打卡信息"""
        selected = tree.selection()
        if not selected:
            return

        item = tree.item(selected[0])
        values = item["values"]

        detail_window = tk.Toplevel()
        detail_window.title("打卡详情")

        info_text = f"""
        员工ID：{values[0]}
        姓  名：{values[1]}
        进入时间：{values[2]}
        离开时间：{values[3]}
        工作位置：{values[4]}
        持续时长：{values[5]}
        """

        ttk.Label(detail_window, text=info_text, justify=tk.LEFT).pack(padx=20, pady=20)
        ttk.Button(detail_window, text="关闭", command=detail_window.destroy).pack(pady=10)

    def manage_locations(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("管理位置")
        dlg.geometry("500x400")

        # Treeview显示位置列表
        columns = ("位置编号", "小时工资")
        tree = ttk.Treeview(dlg, columns=columns, show='headings')
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150)
        tree.pack(fill=tk.BOTH, expand=True, pady=10)

        def load_locations():
            for row in tree.get_children():
                tree.delete(row)
            with sqlite3.connect(DB_NAME) as conn:
                for loc_id, rate in conn.execute('SELECT location_id, hourly_rate FROM Location'):
                    tree.insert('', tk.END, values=(loc_id, f"{rate:.2f}"))

        load_locations()

        def validate_location_id(loc_id):
            """验证位置编号格式"""
            if not loc_id.startswith('T'):
                return False
            try:
                num = int(loc_id[1:])
                return 1 <= num <= 50
            except ValueError:
                return False

        def add_location():
            """添加新位置"""
            top = tk.Toplevel(dlg)
            top.title("添加位置")
            top.resizable(False, False)

            # 位置编号输入
            ttk.Label(top, text="位置编号(T001-T050):").grid(row=0, column=0, padx=10, pady=5, sticky='e')
            entry_id = ttk.Entry(top, width=15)
            entry_id.grid(row=0, column=1, padx=10, pady=5)

            # 小时工资输入
            ttk.Label(top, text="小时工资(元):").grid(row=1, column=0, padx=10, pady=5, sticky='e')
            entry_rate = ttk.Entry(top, width=15)
            entry_rate.grid(row=1, column=1, padx=10, pady=5)

            def save_new():
                loc_id = entry_id.get().strip()
                rate_str = entry_rate.get().strip()
                # 验证位置编号
                if not validate_location_id(loc_id):
                    messagebox.showerror("错误", "位置编号格式不正确，应为T001-T050")
                    entry_id.focus_set()
                    return
                # 验证小时工资
                try:
                    rate = round(float(rate_str), 2)  # 保留两位小数
                    if rate <= 0:
                        raise ValueError
                except ValueError:
                    messagebox.showerror("错误", "小时工资必须为正数且最多两位小数")
                    entry_rate.focus_set()
                    return
                if not loc_id:
                    messagebox.showerror("错误", "位置编号不能为空")
                    return
                # 保存到数据库
                with sqlite3.connect(DB_NAME) as conn:
                    try:
                        conn.execute('INSERT INTO Location (location_id, hourly_rate) VALUES (?, ?)', (loc_id, rate))
                        conn.commit()
                        messagebox.showinfo("成功", "添加位置成功")
                        top.destroy()
                        load_locations()
                    except sqlite3.IntegrityError:
                        messagebox.showerror("错误", "位置编号已存在")

            ttk.Button(top, text="保存", command=save_new).grid(row=2, column=0, columnspan=2, pady=10)

        def edit_location():
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("警告", "请选择要修改的位置")
                return
            item = tree.item(selected[0])
            loc_id, rate = item['values']

            def save_edit():
                rate_str = entry_rate.get().strip()

                try:
                    new_rate = round(float(rate_str), 2)  # 保留两位小数
                    if new_rate <= 0:
                        raise ValueError
                except ValueError:
                    messagebox.showerror("错误", "小时工资必须为正数且最多两位小数")
                    entry_rate.focus_set()
                    return

                with sqlite3.connect(DB_NAME) as conn:
                    conn.execute('UPDATE Location SET hourly_rate=? WHERE location_id=?',
                                 (new_rate, loc_id))
                    conn.commit()
                    messagebox.showinfo("成功", "修改位置成功")
                    top.destroy()
                    load_locations()

            top = tk.Toplevel(dlg)
            top.title("修改位置")

            # 显示位置编号(不可修改)
            ttk.Label(top, text="位置编号:").grid(row=0, column=0, padx=10, pady=5, sticky='e')
            ttk.Label(top, text=loc_id).grid(row=0, column=1, padx=10, pady=5, sticky='w')
            # 小时工资输入
            ttk.Label(top, text="小时工资(元):").grid(row=1, column=0, padx=10, pady=5, sticky='e')
            entry_rate = ttk.Entry(top, width=15)
            entry_rate.insert(0, rate)
            entry_rate.grid(row=1, column=1, padx=10, pady=5)

            ttk.Button(top, text="保存", command=save_edit, width=10).grid(row=2, column=0, padx=5, pady=10, sticky='e')
            ttk.Button(top, text="取消", command=top.destroy, width=10).grid(row=2, column=1, padx=5, pady=10,
                                                                             sticky='w')  # 按钮框架

        btn_frame = ttk.Frame(dlg)
        btn_frame.pack(pady=10)

        # ttk.Button(btn_frame, text="添加位置", command=add_location).grid(row=0, column=0, padx=5)
        # ttk.Button(btn_frame, text="修改位置", command=edit_location).grid(row=0, column=1, padx=5)
        def delete_location():
            """删除位置"""
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("警告", "请先选择要删除的位置")
                return

            loc_id = tree.item(selected[0])['values'][0]

            if messagebox.askyesno("确认", f"确定要删除位置 {loc_id} 吗？"):
                with sqlite3.connect(DB_NAME) as conn:
                    try:
                        conn.execute('DELETE FROM Location WHERE location_id=?', (loc_id,))
                        conn.commit()
                        messagebox.showinfo("成功", "位置已删除")
                        load_locations()
                    except sqlite3.IntegrityError:
                        messagebox.showerror("错误", "该位置有关联数据，无法删除")

            # 操作按钮框架

        btn_frame = ttk.Frame(dlg)
        btn_frame.pack(fill='x', padx=10, pady=5)

        ttk.Button(btn_frame, text="添加位置信息", command=add_location).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="修改位置信息", command=edit_location).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="删除", command=delete_location).pack(side='right', padx=5)
        ttk.Button(btn_frame, text="刷新", command=load_locations).pack(side='right', padx=5)


def generate_report(self):
    month = simpledialog.askstring("生成报表", "输入月份 (YYYY-MM):")
    if month:
        with sqlite3.connect('attendance.db') as conn:
            df = pd.read_sql('''
                    SELECT e.name, s.total_salary 
                    FROM Salary s 
                    JOIN Employee e ON s.employee_id = e.employee_id 
                    WHERE s.month = ?
                ''', conn, params=(month,))

        if not df.empty:
            # 创建图表窗口
            report_window = tk.Toplevel()
            report_window.title(f"{month} 工资报表")

            # 设置中文字体
            plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
            plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号

            fig = plt.Figure(figsize=(8, 4))
            ax = fig.add_subplot(111)
            df.plot(kind='bar', x='name', y='total_salary', ax=ax)

            # 设置图表标题和标签
            ax.set_title(f"{month} 工资报表")
            ax.set_xlabel("员工姓名")
            ax.set_ylabel("工资（元）")

            canvas = FigureCanvasTkAgg(fig, master=report_window)
            canvas.draw()
            canvas.get_tk_widget().pack()
        else:
            messagebox.showwarning("无数据", "指定月份没有工资记录")


class EmployeeApp:
    def __init__(self, root, employee_id):
        self.root = root
        self.employee_id = employee_id
        self.root.title(f"考勤管理系统 - 员工 {self.employee_id}")
        self.root.geometry("1000x700")
        self.root.configure(bg="#f5f5f5")

        # 自定义字体
        self.title_font = tkfont.Font(family="Microsoft YaHei", size=18, weight="bold")
        self.card_title_font = tkfont.Font(family="Microsoft YaHei", size=12, weight="bold")
        self.button_font = tkfont.Font(family="Microsoft YaHei", size=10)
        self.info_font = tkfont.Font(family="Microsoft YaHei", size=10)
        self.create_widgets()
        # self.root = root
        # self.root.title("考勤管理系统 - 员工")
        # self.root.geometry("800x600")
        # self.employee_id = employee_id

        # self.create_widgets()

    def create_widgets(self):
        # 顶部标题栏
        header_frame = tk.Frame(self.root, bg="#2c3e50", height=80)
        header_frame.pack(fill=tk.X, padx=0, pady=0)

        # 标题文字
        tk.Label(
            header_frame,
            text=f"员工工作台 · {self.employee_id}",
            font=self.title_font,
            bg="#2c3e50",
            fg="white",
            padx=20
        ).pack(side=tk.LEFT)

        # 右侧用户信息
        user_frame = tk.Frame(header_frame, bg="#2c3e50")
        user_frame.pack(side=tk.RIGHT, padx=20)

        # 主内容区域
        main_frame = tk.Frame(self.root, bg="#f5f5f5", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 个人信息卡片
        self.create_card(
            main_frame,
            "个人信息",
            ["查看个人信息", "修改个人信息"],
            [self.view_personal_info, self.edit_personal_info],
            "#3498db",
            row=0,
            column=0
        )

        # 考勤卡片
        self.create_card(
            main_frame,
            "考勤管理",
            ["考勤记录"],
            [self.show_attendance_records],
            "#2ecc71",
            row=0,
            column=1
        )

        # 工资卡片
        self.create_card(
            main_frame,
            "工资查询",
            ["月工资", "周工资"],
            [self.view_monthly_salary, self.view_weekly_salary],
            "#e74c3c",
            row=1,
            column=0
        )

        # 系统卡片
        self.create_card(
            main_frame,
            "系统",
            ["退出系统"],
            [self.root.quit],
            "#9b59b6",
            row=1,
            column=1
        )

        # 底部状态栏
        status_frame = tk.Frame(self.root, bg="#ecf0f1", height=30)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_label = tk.Label(
            status_frame,
            text="就绪",
            font=("Microsoft YaHei", 9),
            bg="#ecf0f1",
            fg="#7f8c8d"
        )
        self.status_label.pack(side=tk.LEFT, padx=10)

        tk.Label(
            status_frame,
            text="© 2025 考勤管理系统",
            font=("Microsoft YaHei", 9),
            bg="#ecf0f1",
            fg="#7f8c8d"
        ).pack(side=tk.RIGHT, padx=10)

    def create_card(self, parent, title, buttons, commands, color, row, column):
        """创建卡片式布局"""
        card_frame = tk.Frame(
            parent,
            bg="white",
            relief=tk.RAISED,
            borderwidth=1,
            padx=15,
            pady=15,
            highlightbackground="#ddd",
            highlightthickness=1
        )
        card_frame.grid(row=row, column=column, padx=15, pady=15, sticky="nsew")
        parent.grid_rowconfigure(row, weight=1)
        parent.grid_columnconfigure(column, weight=1)

        # 卡片标题
        title_frame = tk.Frame(card_frame, bg=color)
        title_frame.pack(fill=tk.X, pady=(0, 15))

        tk.Label(
            title_frame,
            text=title,
            font=self.card_title_font,
            bg=color,
            fg="white",
            padx=10,
            pady=8
        ).pack()

        # 卡片按钮
        for btn_text, cmd in zip(buttons, commands):
            btn = tk.Button(
                card_frame,
                text=btn_text,
                command=cmd,
                font=self.button_font,
                bg="white",
                fg="#2c3e50",
                activebackground="#ecf0f1",
                activeforeground="#2c3e50",
                relief=tk.FLAT,
                padx=15,
                pady=8,
                bd=0,
                highlightthickness=0,
                cursor="hand2"
            )
            btn.pack(fill=tk.X, pady=5)
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg="#f8f9fa"))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg="white"))

    def face_attendance(self):
        # 加载面部编码
        try:
            with open('face_encodings.pkl', 'rb') as f:
                face_encodings_data = pickle.load(f)
        except FileNotFoundError:
            messagebox.showerror("错误", "未找到面部编码文件，请先录入员工面部信息！")
            return

        # 打开摄像头
        cap = cv2.VideoCapture(0)
        messagebox.showinfo("提示", "请对准摄像头进行面部识别")
        known_face_encodings = list(face_encodings_data.values())
        known_face_encodings = [np.frombuffer(encoding) for encoding in known_face_encodings]
        known_face_ids = list(face_encodings_data.keys())

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # 转换图像为RGB格式
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # 检测人脸位置
            face_locations = face_recognition.face_locations(rgb_frame)
            face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

            for face_encoding in face_encodings:
                matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
                face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
                best_match_index = np.argmin(face_distances)

                if matches[best_match_index]:
                    employee_id = known_face_ids[best_match_index]
                    check_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    location = 'T001'  # 默认位置编号

                    with sqlite3.connect('attendance.db') as conn:
                        c = conn.cursor()
                        c.execute(''' 
                            INSERT INTO Attendance (employee_id, location, check_time)
                            VALUES (?, ?, ?)
                        ''', (employee_id, location, check_time))

                    messagebox.showinfo("成功", f"打卡成功！\n员工ID：{employee_id}\n时间：{check_time}")
                    cap.release()
                    cv2.destroyAllWindows()  # 关闭摄像头
                    return

            cv2.imshow('面部识别', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()
        messagebox.showinfo("提示", "未识别到匹配的面部，请重试！")

    def view_personal_info(self):
        """查看个人信息"""
        with sqlite3.connect(DB_NAME) as conn:
            c = conn.cursor()
            c.execute('''SELECT employee_id, name, age, wage_level, phone 
                        FROM Employee WHERE employee_id = ?''', (self.employee_id,))
            data = c.fetchone()

        if not data:
            messagebox.showerror("错误", "未找到个人信息！")
            return

        info_window = tk.Toplevel()
        info_window.title("个人信息")

        columns = ("ID", "姓名", "年龄", "工资级别", "电话")
        for i, (col, value) in enumerate(zip(columns, data)):
            ttk.Label(info_window, text=f"{col}:").grid(row=i, column=0, padx=5, pady=5, sticky=tk.W)
            ttk.Label(info_window, text=value).grid(row=i, column=1, padx=5, pady=5, sticky=tk.W)

    def edit_personal_info(self):
        """修改个人信息"""
        # 获取当前信息
        with sqlite3.connect(DB_NAME) as conn:
            c = conn.cursor()
            c.execute('''SELECT name, age, phone 
                        FROM Employee WHERE employee_id = ?''', (self.employee_id,))
            current_data = c.fetchone()

        edit_dialog = tk.Toplevel()
        edit_dialog.title("修改个人信息")

        fields = ["姓名", "年龄", "电话"]
        entries = []

        # 原有信息字段
        for i, (field, value) in enumerate(zip(fields, current_data)):
            ttk.Label(edit_dialog, text=field).grid(row=i, column=0, padx=5, pady=5)
            entry = ttk.Entry(edit_dialog)
            entry.insert(0, value)
            entry.grid(row=i, column=1, padx=5, pady=5)
            entries.append(entry)

        # 新增密码修改字段
        ttk.Label(edit_dialog, text="新密码（留空不修改）").grid(row=3, column=0, padx=5, pady=5)
        new_pwd_entry = ttk.Entry(edit_dialog, show="*")
        new_pwd_entry.grid(row=3, column=1, padx=5, pady=5)

        ttk.Label(edit_dialog, text="确认新密码").grid(row=4, column=0, padx=5, pady=5)
        confirm_pwd_entry = ttk.Entry(edit_dialog, show="*")
        confirm_pwd_entry.grid(row=4, column=1, padx=5, pady=5)

        def update_info():
            # 获取输入值
            new_name = entries[0].get().strip()
            new_age = entries[1].get().strip()
            new_phone = entries[2].get().strip()
            new_pwd = new_pwd_entry.get().strip()
            confirm_pwd = confirm_pwd_entry.get().strip()

            # 输入验证
            if not new_name:
                messagebox.showerror("错误", "姓名不能为空！")
                return
            try:
                int(new_age)  # 验证年龄是否为数字
            except ValueError:
                messagebox.showerror("错误", "年龄必须为数字！")
                return

            # 密码修改验证
            if new_pwd or confirm_pwd:
                if new_pwd != confirm_pwd:
                    messagebox.showerror("错误", "两次输入的密码不一致！")
                    return
                if len(new_pwd) < 6:
                    messagebox.showerror("错误", "密码长度不能少于6位！")
                    return

            try:
                with sqlite3.connect(DB_NAME) as conn:
                    c = conn.cursor()
                    # 更新员工信息
                    c.execute('''UPDATE Employee SET 
                                name = ?, 
                                age = ?, 
                                phone = ?
                                WHERE employee_id = ?''',
                              (new_name, new_age, new_phone, self.employee_id))

                    # 更新密码（如果输入了新密码）
                    if new_pwd:
                        c.execute('UPDATE Users SET password = ? WHERE username = ?',
                                  (new_pwd, self.employee_id))

                    conn.commit()
                messagebox.showinfo("成功", "信息更新成功！")
                edit_dialog.destroy()
            except Exception as e:
                messagebox.showerror("错误", f"更新失败: {str(e)}")

        ttk.Button(edit_dialog, text="提交修改", command=update_info).grid(
            row=5, column=0, columnspan=2, pady=10)

    def view_monthly_salary(self):
        month = simpledialog.askstring("查看月工资", "输入年月 (YYYY-MM):")
        if not month:
            return

        try:
            with sqlite3.connect('attendance.db') as conn:
                c = conn.cursor()
                c.execute('''
                    SELECT total_salary 
                    FROM Salary 
                    WHERE employee_id = ? AND month = ?
                ''', (self.employee_id, month))
                salary_data = c.fetchone()

                if salary_data:
                    messagebox.showinfo("月工资信息", f"{month} 月份工资：{salary_data[0]:.2f} 元")
                else:
                    messagebox.showwarning("无数据", "指定月份没有工资记录")

        except sqlite3.Error as e:
            messagebox.showerror("数据库错误", f"查询失败: {str(e)}")

    def view_weekly_salary(self):
        month = simpledialog.askstring("查看周工资", "输入年月 (YYYY-MM):")
        if not month:
            return

        try:
            with sqlite3.connect('attendance.db') as conn:
                c = conn.cursor()
                # 查询指定月份的所有考勤记录
                c.execute('''
                    SELECT a.check_in_time, a.check_out_time, a.location
                    FROM Attendance a
                    WHERE a.employee_id = ? AND strftime('%Y-%m', a.check_in_time) = ?
                ''', (self.employee_id, month))

                attendance_records = c.fetchall()

                if not attendance_records:
                    messagebox.showwarning("无数据", "指定月份没有考勤记录")
                    return

                # 获取员工的 wage_level
                c.execute('''
                    SELECT wage_level
                    FROM Employee
                    WHERE employee_id = ?
                ''', (self.employee_id,))
                wage_level = c.fetchone()

                if not wage_level:
                    messagebox.showerror("错误", "未找到员工的工资级别")
                    return
                wage_level = wage_level[0]

                # 计算每日工资并按周汇总
                weekly_salary = {}
                first_day_of_month = None

                for record in attendance_records:
                    check_in_time = datetime.strptime(record[0], "%Y-%m-%d %H:%M:%S")
                    check_out_time = datetime.strptime(record[1], "%Y-%m-%d %H:%M:%S") if record[1] else None

                    # 跳过未打卡的记录
                    if not check_out_time:
                        continue

                    # 计算每日工作时长（小时）
                    hours_worked = (check_out_time - check_in_time).total_seconds() / 3600

                    # 获取位置的小时工资率
                    c.execute('''
                        SELECT hourly_rate 
                        FROM Location 
                        WHERE location_id = ?
                    ''', (record[2],))
                    location_data = c.fetchone()

                    if not location_data:
                        messagebox.showerror("错误", f"未找到位置 {record[2]} 的小时工资率")
                        return
                    hourly_rate = location_data[0]

                    # 计算每日工资
                    daily_salary = hours_worked * hourly_rate * wage_level

                    # 确定周数
                    if not first_day_of_month:
                        first_day_of_month = check_in_time.replace(day=1)
                    # 计算当前日期与月份第一天之间的天数差
                    delta_days = (check_in_time - first_day_of_month).days
                    # 计算周数（假设一周从周日开始，可以根据需要调整）
                    week_number = (delta_days // 7) + 1

                    # 按周累加工资
                    if week_number in weekly_salary:
                        weekly_salary[week_number] += daily_salary
                    else:
                        weekly_salary[week_number] = daily_salary

                if weekly_salary:
                    msg = ""
                    for week, salary in sorted(weekly_salary.items()):
                        msg += f"第 {week} 周: {salary:.2f} 元\n"
                    messagebox.showinfo("周工资信息", f"{month} 月每周工资：\n{msg}")
                else:
                    messagebox.showwarning("无数据", "指定月份没有完整的考勤记录")

        except sqlite3.Error as e:
            messagebox.showerror("数据库错误", f"查询失败: {str(e)}")

    def show_attendance_records(self):
        """查看考勤记录（仅限当前员工）"""
        # 创建查询窗口
        records_window = tk.Toplevel(self.root)
        records_window.title("我的考勤记录")
        records_window.geometry("1200x600")

        # ================= 查询条件区域 =================
        filter_frame = ttk.Frame(records_window)
        filter_frame.pack(fill=tk.X, padx=10, pady=10, anchor=tk.N)

        # 移除员工ID输入框，添加提示标签
        ttk.Label(filter_frame, text=f"当前员工ID: {self.employee_id}",
                  font=("Microsoft YaHei", 10)).grid(row=0, column=0, padx=5, sticky=tk.W)

        # 日期范围筛选
        ttk.Label(filter_frame, text="开始日期:").grid(row=0, column=1, padx=5, sticky=tk.W)
        self.start_date = ttk.Entry(filter_frame, width=12)
        self.start_date.grid(row=0, column=2, padx=5, sticky=tk.W)
        self.start_date.insert(0, datetime.now().strftime("%Y-%m-%d"))

        ttk.Label(filter_frame, text="结束日期:").grid(row=0, column=3, padx=5, sticky=tk.W)
        self.end_date = ttk.Entry(filter_frame, width=12)
        self.end_date.grid(row=0, column=4, padx=5, sticky=tk.W)
        self.end_date.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # 查询按钮
        ttk.Button(filter_frame, text="查询",
                   command=lambda: self.load_records(tree)).grid(row=0, column=5, padx=10)

        # ================= 数据表格区域 =================
        table_frame = ttk.Frame(records_window)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 创建Treeview表格（列定义保持不变）
        columns = ("employee_id", "name", "check_in", "check_out", "location", "duration")
        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=20,
            selectmode="browse"
        )

        # 设置列标题和格式（保持不变）
        col_config = [
            ("employee_id", "员工ID", 120),
            ("name", "姓名", 120),
            ("check_in", "进入时间", 180),
            ("check_out", "离开时间", 180),
            ("location", "位置编号", 100),
            ("duration", "工作时长", 100)
        ]

        for col_id, col_text, width in col_config:
            tree.heading(col_id, text=col_text)
            tree.column(col_id, width=width, anchor="center")

        # 添加滚动条（保持不变）
        scroll_y = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        scroll_x = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        # 布局组件（保持不变）
        tree.grid(row=0, column=0, sticky=tk.NSEW)
        scroll_y.grid(row=0, column=1, sticky=tk.NS)
        scroll_x.grid(row=1, column=0, sticky=tk.EW)

        # 设置表格区域自动扩展（保持不变）
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        # ================= 数据加载 =================
        self.load_records(tree)

    def load_records(self, tree):
        """加载考勤记录数据（强制限制为当前员工）"""
        # 清空现有数据
        for item in tree.get_children():
            tree.delete(item)

        # 强制添加当前员工ID条件
        conditions = ["a.employee_id = ?"]  # 直接限定当前员工
        params = [self.employee_id]  # 参数为当前员工ID

        # 日期范围筛选
        try:
            start_date = self.start_date.get().strip()
            end_date = self.end_date.get().strip()

            if start_date:
                datetime.strptime(start_date, "%Y-%m-%d")
                conditions.append("DATE(a.check_in_time) >= ?")
                params.append(start_date)
            if end_date:
                datetime.strptime(end_date, "%Y-%m-%d")
                conditions.append("DATE(a.check_in_time) <= ?")
                params.append(end_date)

        except ValueError:
            messagebox.showerror("日期错误", "日期格式应为YYYY-MM-DD")
            return

        # 构建SQL查询
        base_query = """
            SELECT 
                a.employee_id, 
                e.name, 
                a.check_in_time, 
                a.check_out_time, 
                a.location,
                ROUND((JULIANDAY(a.check_out_time) - JULIANDAY(a.check_in_time)) * 24, 1) AS duration
            FROM Attendance a
            JOIN Employee e ON a.employee_id = e.employee_id
            WHERE """ + " AND ".join(conditions) + " ORDER BY a.check_in_time DESC"

        # 执行查询
        try:
            with sqlite3.connect(DB_NAME) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(base_query, params)
                records = cursor.fetchall()

                if not records:
                    tree.insert("", "end", values=("无相关记录", "", "", "", "", ""))
                    return

                for record in records:
                    # 格式化时间显示（保持不变）
                    check_in = datetime.strptime(record["check_in_time"], "%Y-%m-%d %H:%M:%S").strftime(
                        "%Y-%m-%d %H:%M")
                    check_out = datetime.strptime(record["check_out_time"], "%Y-%m-%d %H:%M:%S").strftime(
                        "%Y-%m-%d %H:%M") if record["check_out_time"] else "未打卡"
                    duration = f"{record['duration']:.1f} 小时" if record["check_out_time"] else "未完成"

                    tree.insert("", "end", values=(
                        record["employee_id"],
                        record["name"],
                        check_in,
                        check_out,
                        record["location"],
                        duration
                    ))

        except sqlite3.Error as e:
            messagebox.showerror("数据库错误", f"查询失败: {str(e)}")
        except Exception as e:
            messagebox.showerror("错误", f"发生未知错误: {str(e)}")

    def export_to_excel(self, tree):
        """导出到Excel文件"""
        items = tree.get_children()
        if not items:
            messagebox.showwarning("无数据", "没有可导出的数据")
            return

        data = []
        columns = ["员工ID", "姓名", "进入时间", "离开时间", "位置", "工作时长"]

        for item in items:
            values = tree.item(item)["values"]
            data.append(dict(zip(columns, values)))

        try:
            df = pd.DataFrame(data)
            df.to_excel("考勤记录.xlsx", index=False)
            messagebox.showinfo("导出成功", "数据已保存到 考勤记录.xlsx")
        except Exception as e:
            messagebox.showerror("导出失败", f"无法创建文件: {str(e)}")

    def show_record_detail(self, tree):
        """显示详细打卡信息"""
        selected = tree.selection()
        if not selected:
            return

        item = tree.item(selected[0])
        values = item["values"]

        detail_window = tk.Toplevel()
        detail_window.title("打卡详情")

        info_text = f"""
        员工ID：{values[0]}
        姓  名：{values[1]}
        进入时间：{values[2]}
        离开时间：{values[3]}
        工作位置：{values[4]}
        持续时长：{values[5]}
        """

        ttk.Label(detail_window, text=info_text, justify=tk.LEFT).pack(padx=20, pady=20)
        ttk.Button(detail_window, text="关闭", command=detail_window.destroy).pack(pady=10)


if __name__ == "__main__":
    # 初始化数据库
    init_db()
    root = tk.Tk()
    app = LoginApp(root)
    root.mainloop()

