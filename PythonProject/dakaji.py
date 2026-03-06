# D:\anaconda\envs\kaoqinyl\python.exe c:\Users\15385\Desktop\智能系统设计\daka2.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import cv2
import face_recognition
import mediapipe as mp
import numpy as np
import random
import sqlite3
import pickle
import os

# 配置
DB_NAME = 'attendance.db'
FACE_DATA_FILE = 'face_encodings.pkl'

# Mediapipe Face Mesh
mp_face_mesh = mp.solutions.face_mesh

# 人脸关键点索引（用于 EAR/MAR 计算）
LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]
MOUTH_INNER = [13, 14, 78, 308, 82, 312]

# ---------- 辅助函数 ----------
def eye_aspect_ratio(landmarks, eye_indices):
    # landmarks: numpy array of shape (N,2) 屏幕坐标
    A = np.linalg.norm(landmarks[eye_indices[1]] - landmarks[eye_indices[5]])
    B = np.linalg.norm(landmarks[eye_indices[2]] - landmarks[eye_indices[4]])
    C = np.linalg.norm(landmarks[eye_indices[0]] - landmarks[eye_indices[3]])
    if C == 0:
        return 0.0
    return (A + B) / (2.0 * C)


def mouth_aspect_ratio(landmarks, mouth_indices):
    # 选择上下嘴唇与左右嘴角进行比值
    # 使用两个上下点和左右点计算
    try:
        A = np.linalg.norm(landmarks[mouth_indices[0]] - landmarks[mouth_indices[1]])  # 上下
        C = np.linalg.norm(landmarks[mouth_indices[2]] - landmarks[mouth_indices[3]])  # 左右
        if C == 0:
            return 0.0
        return A / C
    except Exception:
        return 0.0


class CheckInMachine:
    def __init__(self, root, location_id=None):
        self.root = root
        self.root.title("智能防伪活体人脸打卡机")
        self.root.geometry("900x680")
        self.root.configure(bg='#f0f5f2')

        self.location_id = location_id
        # UI 初始化（会在 choose_location 中弹出选择框，如果 location_id 为 None）
        self.create_widgets()

        if not self.location_id:
            self.location_id = self.choose_location()
        if not self.location_id:
            self.root.destroy()
            return

        # 摄像头与模型状态
        self.cap = None
        self.face_mesh = mp_face_mesh.FaceMesh(refine_landmarks=True)

        # 人脸库
        self.known_ids = []
        self.known_encodings = None
        self.load_face_data()

        # 活体检测要求
        self.required_action = random.choice(["blink", "mouth"])  # 默认随机
        self.liveness_passed = False

        # 眨眼检测状态
        self.blink_detected = False
        self.eye_closed = False
        self.eye_closed_frames = 0

        # 张嘴检测状态
        self.mouth_open_frames = 0

        # 识别结果
        self.recognized_employee = None

        # 启动摄像头循环
        self.setup_camera()

    # ----------------- UI -----------------
    def create_widgets(self):
        main_frame = tk.Frame(self.root, bg='#f0f5f2')
        main_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(main_frame, text=f"当前打卡位置：{self.location_id or '未选择'}",
                 font=('Arial', 16, 'bold'), bg='#f0f5f2', fg='#333').pack(pady=10)

        # 识别信息提示（大号字体）
        self.message_label = tk.Label(main_frame, text="请正对摄像头进行识别...",
                                      font=('Arial', 20, 'bold'),
                                      bg='#f0f5f2', fg='green')
        self.message_label.pack(pady=10)

        # 动作提示
        self.action_label = tk.Label(main_frame, text="", font=('Arial', 14), bg='#f0f5f2')
        self.action_label.pack(pady=5)

        # 视频画面占位
        self.video_frame = tk.Label(main_frame, bg='#f0f5f2')
        self.video_frame.pack(pady=10)

        # 上/下班按钮
        self.check_type = tk.StringVar(value="in")
        btn_frame = tk.Frame(main_frame, bg='#f0f5f2')
        btn_frame.pack(pady=10)

        style = ttk.Style()
        style.configure('TRadiobutton', font=('Arial', 14), background='#f0f5f2', foreground='#333')

        ttk.Radiobutton(btn_frame, text="上班打卡", variable=self.check_type, value="in").grid(row=0, column=0, padx=20)
        ttk.Radiobutton(btn_frame, text="下班打卡", variable=self.check_type, value="out").grid(row=0, column=1, padx=20)

        # 确认打卡按钮
        self.confirm_button = tk.Button(main_frame, text="✅确认打卡", font=('Arial', 16, 'bold'),
                                        command=self.confirm_check_in, bg='#4CAF50', fg='white',
                                        activebackground='#45a049', relief='flat', padx=20, pady=10)
        self.confirm_button.pack(pady=20)
        self.confirm_button.config(state=tk.DISABLED)

    # ----------------- 数据加载 -----------------
    def load_face_data(self):
        # 优先使用 pickle 存储的 face encodings（简单可靠）
        if os.path.exists(FACE_DATA_FILE):
            try:
                with open(FACE_DATA_FILE, 'rb') as f:
                    data = pickle.load(f)
                # data: {employee_id: bytes_encoding}
                self.known_ids = list(data.keys())
                encs = [np.frombuffer(v) for v in data.values()]
                if encs:
                    self.known_encodings = np.array(encs)
                else:
                    self.known_encodings = None
            except Exception as e:
                messagebox.showerror("错误", f"加载人脸库失败: {e}")
                self.known_encodings = None
        else:
            # 可选：从数据库加载（如果你把编码存进数据库）
            self.known_encodings = None

    # ----------------- 摄像头 -----------------
    def setup_camera(self):
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            messagebox.showerror("错误", "无法打开摄像头")
            self.root.destroy()
            return

        # 更新动作提示
        self.action_label.config(text=f"动作验证：{'请眨眼一次' if self.required_action=='blink' else '请张嘴一次'}")

        # 启动循环
        self.update_camera()

    def update_camera(self):
        # 读取一帧并处理（把两个原有的 update_camera 逻辑合并）
        ret, frame = self.cap.read()
        if not ret:
            self.root.after(100, self.update_camera)
            return

        # 缩小一倍加速处理
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

        # ---------------- 人脸检测与识别（每 N 帧） ----------------
        if not hasattr(self, 'frame_counter'):
            self.frame_counter = 0
        self.frame_counter += 1

        if self.frame_counter % 5 == 0:
            # 使用 face_recognition 的快速人脸定位
            face_locations = face_recognition.face_locations(rgb_small)
            if face_locations:
                # 仅处理第一张脸
                face_encoding = face_recognition.face_encodings(rgb_small, [face_locations[0]])[0]

                if self.known_encodings is not None and len(self.known_encodings) > 0:
                    # 计算距离并选择最优匹配
                    distances = face_recognition.face_distance(self.known_encodings, face_encoding)
                    best_idx = np.argmin(distances)
                    if distances[best_idx] < 0.5:  # 可调阈值
                        self.recognized_employee = self.known_ids[best_idx]
                        self.message_label.config(text=f"已识别员工：{self.recognized_employee}", fg='green')
                    else:
                        self.recognized_employee = None
                        self.message_label.config(text="未识别到有效员工，请重新识别", fg='orange')
                else:
                    self.message_label.config(text="人脸库为空，请管理员录入", fg='red')
            else:
                self.recognized_employee = None
                self.message_label.config(text="未检测到人脸", fg='orange')

        # ---------------- 活体检测（Mediapipe） ----------------
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(frame_rgb)
        if results.multi_face_landmarks:
            # 取第一张脸
            face_landmarks = results.multi_face_landmarks[0]
            h, w, _ = frame.shape
            landmarks = np.array([(lm.x * w, lm.y * h) for lm in face_landmarks.landmark])

            # 计算 EAR
            left_ear = eye_aspect_ratio(landmarks, LEFT_EYE)
            right_ear = eye_aspect_ratio(landmarks, RIGHT_EYE)
            ear = (left_ear + right_ear) / 2.0

            # 计算 MAR
            mar = mouth_aspect_ratio(landmarks, MOUTH_INNER)

            # 眨眼检测（简单的闭合-张开逻辑）
            EAR_CLOSE_THRESH = 0.20
            EAR_OPEN_THRESH = 0.25
            if ear < EAR_CLOSE_THRESH:
                self.eye_closed = True
                self.eye_closed_frames += 1
            else:
                if self.eye_closed and self.eye_closed_frames >= 1:
                    # 闭合后恢复，计为一次眨眼
                    self.blink_detected = True
                self.eye_closed = False
                self.eye_closed_frames = 0

            # 张嘴检测
            MAR_OPEN_THRESH = 0.55
            if mar > MAR_OPEN_THRESH:
                self.mouth_open_frames += 1
            else:
                if self.mouth_open_frames >= 1:
                    # 检测到张嘴（至少一帧）
                    mouth_opened = True
                else:
                    mouth_opened = False
                self.mouth_open_frames = 0

            # 根据 required_action 判断是否通过
            if self.required_action == 'blink':
                if self.blink_detected:
                    self.liveness_passed = True
                    self.action_label.config(text="✅ 眨眼检测通过", fg='green')
            else:  # mouth
                if mar > MAR_OPEN_THRESH:
                    self.liveness_passed = True
                    self.action_label.config(text="✅ 张嘴检测通过", fg='green')
        else:
            # 没有检测到面部网格，重置一些临时状态（不重置已检测到的 blink_detected）
            pass

        # ---------------- 控制确认按钮（需人脸识别 + 活体通过） ----------------
        if self.recognized_employee and self.liveness_passed:
            self.confirm_button.config(state=tk.NORMAL)
        else:
            self.confirm_button.config(state=tk.DISABLED)

        # ---------------- 显示到 Tk 界面 ----------------
        try:
            rgb_small_display = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = cv2.resize(rgb_small_display, (720, 480))
            data = cv2.imencode('.png', img)[1].tobytes()
            if not hasattr(self, 'photo_image'):
                self.photo_image = tk.PhotoImage(data=data)
            else:
                self.photo_image.configure(data=data)
            self.video_frame.configure(image=self.photo_image)
        except Exception:
            # fallback to cv2 window if PhotoImage fails
            cv2.imshow('Camera', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                self.close()
                return

        self.root.after(30, self.update_camera)

    # ----------------- 打卡逻辑 -----------------
    def confirm_check_in(self):
        # 只允许在识别并且活体通过的情况下打卡
        if not self.recognized_employee:
            self.message_label.config(text="❌ 未识别人脸", fg='red')
            return
        if not self.liveness_passed:
            self.message_label.config(text="❌ 动作验证未通过", fg='red')
            return

        employee_id = self.recognized_employee
        check_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        check_type = self.check_type.get()

        try:
            with sqlite3.connect(DB_NAME) as conn:
                c = conn.cursor()
                c.execute('''
                    SELECT check_in_time, check_out_time, record_id
                    FROM Attendance
                    WHERE employee_id=?
                    ORDER BY check_in_time DESC
                    LIMIT 1
                ''', (employee_id,))
                last_record = c.fetchone()

                if check_type == 'in':
                    if last_record and last_record[1] is None:
                        raise ValueError('请先完成上次的下班打卡')
                    c.execute('''
                        INSERT INTO Attendance (employee_id, location, check_in_time)
                        VALUES (?, ?, ?)
                    ''', (employee_id, self.location_id, check_time))
                    self.message_label.config(text=f"✅上班打卡成功！时间：{check_time}", fg='blue')
                    self.root.after(3000, self.reset_message)

                else:  # out
                    if not last_record:
                        raise ValueError('未检测到上班打卡记录')
                    if last_record[1] is not None:
                        raise ValueError('上次已完成下班打卡，请重新上班打卡')

                    check_in_time = datetime.strptime(last_record[0], "%Y-%m-%d %H:%M:%S")
                    check_out_time = datetime.strptime(check_time, "%Y-%m-%d %H:%M:%S")
                    time_diff = check_out_time - check_in_time
                    if time_diff.total_seconds() > 86400:
                        messagebox.showinfo("打卡超时", "打卡超过24小时，已删除该次上班打卡记录，请重新打卡")
                        c.execute('DELETE FROM Attendance WHERE record_id=?', (last_record[2],))
                        conn.commit()
                        return

                    c.execute('UPDATE Attendance SET check_out_time=? WHERE employee_id=? AND check_out_time IS NULL',
                              (check_time, employee_id))
                    self.message_label.config(text=f"✅下班打卡成功！时间：{check_time}", fg='blue')

                conn.commit()

            # 打卡后重置识别状态，防止重复打卡
            self.recognized_employee = None
            self.liveness_passed = False
            self.blink_detected = False
            self.confirm_button.config(state=tk.DISABLED)

        except Exception as e:
            self.message_label.config(text=f"❌ 打卡失败：{e}", fg='red')

    def reset_message(self):
        self.message_label.config(text="请正对摄像头进行识别...", fg='green')
        # 随机更换下一次的动作要求
        self.required_action = random.choice(["blink", "mouth"])
        self.action_label.config(text=f"动作验证：{'请眨眼一次' if self.required_action=='blink' else '请张嘴一次'}")

    def choose_location(self):
        with sqlite3.connect(DB_NAME) as conn:
            c = conn.cursor()
            c.execute("SELECT location_id FROM Location")
            locations = [row[0] for row in c.fetchall()]

        if not locations:
            messagebox.showerror("错误", "请联系管理员配置位置信息")
            return None

        dlg = tk.Toplevel()
        dlg.title("选择打卡位置")
        dlg.geometry("400x250")
        dlg.configure(bg='#f0f5f2')

        location_var = tk.StringVar()
        tk.Label(dlg, text="请选择当前位置编号：", font=('Arial', 12), bg='#f0f5f2').pack(pady=15)
        cb = ttk.Combobox(dlg, textvariable=location_var, values=locations, font=('Arial', 12))
        cb.pack()

        confirmed = [False]

        def on_confirm():
            if location_var.get() in locations:
                confirmed[0] = True
                dlg.destroy()

        tk.Button(dlg, text="确认", command=on_confirm,
                  font=('Arial', 12), bg='#4CAF50', fg='white', relief='flat', padx=10).pack(pady=20)
        dlg.wait_window()

        return location_var.get() if confirmed[0] else None

    def close(self):
        try:
            if hasattr(self, 'cap') and self.cap:
                self.cap.release()
        except Exception:
            pass
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
        try:
            self.face_mesh.close()
        except Exception:
            pass

    def __del__(self):
        self.close()


if __name__ == '__main__':
    root = tk.Tk()
    location = None
    app = CheckInMachine(root, location)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()
