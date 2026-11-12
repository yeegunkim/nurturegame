

2026년도 2학기 | 파이썬응용 | 최웅교수님
팀 프로젝트

[기말고사.py.py](https://github.com/user-attachments/files/34733168/py.py)# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import messagebox
import random
from pathlib import Path

# 이미지 파일은 이 파이썬 파일과 같은 폴더에 있어야 합니다.
BASE_DIR = Path(__file__).resolve().parent
BACKGROUND_FILE = BASE_DIR / "kangnam_campus_bg.png"
PROFESSOR_FILE = BASE_DIR / "professor_pixel.png"

# 게임 화면 설정
WIDTH = 900
HEIGHT = 620
PADDLE_W = 150
PADDLE_H = 18
BALL_SIZE = 72

root = tk.Tk()
root.title("강남대학교 교수님 핑퐁")
root.resizable(False, False)

# 이미지 파일 불러오기
try:
    bg_photo = tk.PhotoImage(file=str(BACKGROUND_FILE))
    professor_photo = tk.PhotoImage(file=str(PROFESSOR_FILE))
except tk.TclError as e:
    messagebox.showerror(
        "이미지 파일 오류",
        "이미지 파일을 찾을 수 없습니다.\n"
        "kangnam_campus_bg.png와 professor_pixel.png가\n"
        "파이썬 파일과 같은 폴더에 있는지 확인하세요.\n\n"
        f"오류 내용: {e}"
    )
    root.destroy()
    raise SystemExit

canvas = tk.Canvas(
    root, width=WIDTH, height=HEIGHT,
    highlightthickness=0, bg="#b8ddff"
)
canvas.pack()

# 배경 이미지
canvas.create_image(0, 0, image=bg_photo, anchor="nw")

# 게임 상태 및 공의 시작 위치
score = 0
running = True
ball_x = WIDTH / 2
ball_y = HEIGHT / 2
ball_dx = random.choice([-4.0, 4.0])
ball_dy = 4.5

# 패들 위치
paddle_x = WIDTH / 2
paddle_y = HEIGHT - 48

# 상단 점수판
canvas.create_rectangle(0, 0, WIDTH, 60, fill="#142536", outline="")
score_text = canvas.create_text(
    22, 30, anchor="w", text="점수: 0",
    fill="white", font=("맑은 고딕", 18, "bold")
)
canvas.create_text(
    WIDTH - 18, 30, anchor="e",
    text="마우스 또는 ← → 키로 패들 이동",
    fill="white", font=("맑은 고딕", 12)
)

# 패들
paddle = canvas.create_rectangle(
    paddle_x - PADDLE_W / 2, paddle_y - PADDLE_H / 2,
    paddle_x + PADDLE_W / 2, paddle_y + PADDLE_H / 2,
    fill="#173d5c", outline="white", width=3
)

# 교수님 캐릭터 이미지가 공 역할을 합니다.
ball = canvas.create_image(ball_x, ball_y, image=professor_photo)

# 시작 안내 및 게임 오버 안내창
message_bg = canvas.create_rectangle(
    230, 245, 670, 375, fill="#142536",
    outline="white", width=2, state="hidden"
)
message = canvas.create_text(
    WIDTH / 2, 290, text="", fill="white",
    font=("맑은 고딕", 22, "bold"),
    justify="center", state="hidden"
)
hint = canvas.create_text(
    WIDTH / 2, 335, text="", fill="#ffed9c",
    font=("맑은 고딕", 12), state="hidden"
)

def move_paddle(x):
    """패들을 화면 안에서 좌우로 이동합니다."""
    global paddle_x
    paddle_x = max(PADDLE_W / 2, min(WIDTH - PADDLE_W / 2, x))
    canvas.coords(
        paddle,
        paddle_x - PADDLE_W / 2, paddle_y - PADDLE_H / 2,
        paddle_x + PADDLE_W / 2, paddle_y + PADDLE_H / 2
    )

def mouse_move(event):
    if running:
        move_paddle(event.x)

def left_key(event):
    if running:
        move_paddle(paddle_x - 40)

def right_key(event):
    if running:
        move_paddle(paddle_x + 40)

canvas.bind("<Motion>", mouse_move)
root.bind("<Left>", left_key)
root.bind("<Right>", right_key)

def show_message(title, detail):
    canvas.itemconfigure(message, text=title, state="normal")
    canvas.itemconfigure(message_bg, state="normal")
    canvas.itemconfigure(hint, text=detail, state="normal")
    canvas.tag_raise(message_bg)
    canvas.tag_raise(message)
    canvas.tag_raise(hint)

def game_over():
    global running
    running = False
    show_message(
        f"게임 오버!\n최종 점수: {score}",
        "R 키 또는 다시 시작 버튼을 누르세요"
    )

def game_loop():
    global ball_x, ball_y, ball_dx, ball_dy, score

    if not running:
        return

    ball_x += ball_dx
    ball_y += ball_dy
    half = BALL_SIZE / 2

    # 화면 좌우 벽에 닿으면 방향을 바꿉니다.
    if ball_x - half <= 0:
        ball_x = half
        ball_dx = abs(ball_dx)
    elif ball_x + half >= WIDTH:
        ball_x = WIDTH - half
        ball_dx = -abs(ball_dx)

    # 화면 위쪽에 닿으면 아래로 튕깁니다.
    if ball_y - half <= 62:
        ball_y = 62 + half
        ball_dy = abs(ball_dy)

    # 패들과 공이 닿았는지 확인합니다.
    paddle_left = paddle_x - PADDLE_W / 2
    paddle_right = paddle_x + PADDLE_W / 2

    if (
        ball_dy > 0
        and ball_y + half >= paddle_y - PADDLE_H / 2
        and ball_y - half <= paddle_y + PADDLE_H / 2
        and paddle_left <= ball_x <= paddle_right
    ):
        ball_y = paddle_y - PADDLE_H / 2 - half
        ball_dy = -abs(ball_dy)

        # 패들의 중앙에서 얼마나 벗어났는지에 따라 공의 방향을 조절합니다.
        offset = (ball_x - paddle_x) / (PADDLE_W / 2)
        ball_dx += offset * 1.5

        # 점수가 올라갈 때마다 공의 속도를 조금씩 높입니다.
        ball_dx *= 1.04
        ball_dy *= 1.04

        # 공의 최대 속도를 제한합니다.
        max_speed = 12
        current_speed = (ball_dx ** 2 + ball_dy ** 2) ** 0.5
        if current_speed > max_speed:
            ball_dx = ball_dx / current_speed * max_speed
            ball_dy = ball_dy / current_speed * max_speed

        score += 1
        canvas.itemconfigure(score_text, text=f"점수: {score}")

    # 공이 화면 아래로 떨어지면 게임이 끝납니다.
    if ball_y - half > HEIGHT:
        game_over()
        return

    canvas.coords(ball, ball_x, ball_y)
    root.after(16, game_loop)

def reset_game():
    global score, ball_x, ball_y, ball_dx, ball_dy, running

    score = 0
    ball_x = WIDTH / 2
    ball_y = HEIGHT / 2
    ball_dx = random.choice([-4.0, 4.0])
    ball_dy = 4.5
    running = True

    canvas.itemconfigure(score_text, text="점수: 0")
    canvas.itemconfigure(message_bg, state="hidden")
    canvas.itemconfigure(message, state="hidden")
    canvas.itemconfigure(hint, state="hidden")

    move_paddle(WIDTH / 2)
    canvas.coords(ball, ball_x, ball_y)
    game_loop()

def restart_key(event):
    if not running:
        reset_game()

root.bind("r", restart_key)
root.bind("R", restart_key)

button = tk.Button(
    root, text="다시 시작", command=reset_game,
    font=("맑은 고딕", 10, "bold")
)
button.pack(pady=5)

# 게임 시작 안내
show_message(
    "강남대 교수님 핑퐁!",
    "마우스로 패들을 움직여 공을 받아보세요."
)

def hide_intro():
    if running and score == 0:
        canvas.itemconfigure(message_bg, state="hidden")
        canvas.itemconfigure(message, state="hidden")
        canvas.itemconfigure(hint, state="hidden")

root.after(1500, hide_intro)
root.after(1600, game_loop)
root.mainloop()




미니게임 이름: 핑퐁게임
미니게임 제작자: 신명빈
