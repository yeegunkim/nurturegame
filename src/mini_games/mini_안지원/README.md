# nurturegame

2026년도 2학기 | 파이썬응용 | 최웅교수님
팀 프로젝트

미니게임 이름: 스도쿠
미니게임 제작자: 안지원


import copy
import random
import time
import tkinter as tk
from tkinter import ttk, messagebox


# -------------------- 스도쿠 문제 생성 --------------------
def is_valid(board, row, col, number):
    """해당 칸에 number를 넣어도 스도쿠 규칙에 맞는지 확인합니다."""
    for i in range(9):
        if board[row][i] == number:
            return False
        if board[i][col] == number:
            return False

    box_row = (row // 3) * 3
    box_col = (col // 3) * 3

    for r in range(box_row, box_row + 3):
        for c in range(box_col, box_col + 3):
            if board[r][c] == number:
                return False

    return True


def fill_board(board):
    """빈 칸을 채워 완성된 스도쿠 정답판을 무작위로 만듭니다."""
    for row in range(9):
        for col in range(9):
            if board[row][col] == 0:
                numbers = list(range(1, 10))
                random.shuffle(numbers)

                for number in numbers:
                    if is_valid(board, row, col, number):
                        board[row][col] = number
                        if fill_board(board):
                            return True
                        board[row][col] = 0

                return False

    return True


def find_best_empty_cell(board):
    """가능한 숫자가 가장 적은 빈칸을 찾아 정답 개수를 빠르게 셉니다."""
    best_cell = None
    best_candidates = None

    for row in range(9):
        for col in range(9):
            if board[row][col] == 0:
                candidates = [
                    number for number in range(1, 10)
                    if is_valid(board, row, col, number)
                ]

                if len(candidates) == 0:
                    return row, col, []

                if best_candidates is None or len(candidates) < len(best_candidates):
                    best_cell = (row, col)
                    best_candidates = candidates

                    if len(best_candidates) == 1:
                        return row, col, best_candidates

    if best_cell is None:
        return None, None, None

    return best_cell[0], best_cell[1], best_candidates


def count_solutions(board, limit=2):
    """퍼즐의 정답이 몇 개인지 셉니다. 2개 이상이면 더 세지 않습니다."""
    row, col, candidates = find_best_empty_cell(board)

    if row is None:
        return 1
    if not candidates:
        return 0

    total = 0
    for number in candidates:
        board[row][col] = number
        total += count_solutions(board, limit - total)
        board[row][col] = 0

        if total >= limit:
            return total

    return total


def make_puzzle(difficulty):
    """난이도에 맞는 문제를 만들고, 정답이 하나인지 확인합니다."""
    solution = [[0 for _ in range(9)] for _ in range(9)]
    fill_board(solution)
    puzzle = copy.deepcopy(solution)

    # 숫자를 비울 목표 개수입니다. 전문가일수록 빈칸이 많습니다.
    blank_targets = {
        # 쉬움은 기존 보통 수준, 보통과 전문가는 더 많은 빈칸으로 조정
        "쉬움": 46,
        "보통": 52,
        "전문가": 58,
    }
    target = blank_targets[difficulty]

    cells = [(row, col) for row in range(9) for col in range(9)]
    random.shuffle(cells)
    blanks = 0

    for row, col in cells:
        if blanks >= target:
            break

        saved_number = puzzle[row][col]
        puzzle[row][col] = 0

        # 지운 뒤에도 정답이 하나뿐일 때만 빈칸으로 둡니다.
        test_board = copy.deepcopy(puzzle)
        if count_solutions(test_board) == 1:
            blanks += 1
        else:
            puzzle[row][col] = saved_number

    return puzzle, solution


# -------------------- 스도쿠 게임 화면 --------------------
class SudokuGame:
    def __init__(self, root):
        self.root = root
        self.root.title("스도쿠 게임")
        self.root.configure(bg="#f3f6f7")
        self.root.resizable(False, False)

        self.difficulty = tk.StringVar(value="쉬움")
        self.mistakes = 0
        self.game_over = False
        self.won = False
        self.selected_cell = None
        self.highlight_number = None
        self.start_time = time.time()
        self.puzzle = []
        self.solution = []
        self.board = []
        self.cell_buttons = []
        self.number_buttons = []

        self.build_screen()
        self.new_game()
        self.root.bind_all("<KeyPress>", self.on_key_press)
        self.update_timer()

    def build_screen(self):
        main = tk.Frame(self.root, bg="#f3f6f7", padx=18, pady=18)
        main.pack()

        title = tk.Label(
            main, text="SUDOKU", font=("맑은 고딕", 23, "bold"),
            fg="#263b3b", bg="#f3f6f7"
        )
        title.pack(pady=(0, 2))

        subtitle = tk.Label(
            main, text="가로 · 세로 · 3×3 칸에 1~9를 한 번씩!",
            font=("맑은 고딕", 10), fg="#637575", bg="#f3f6f7"
        )
        subtitle.pack(pady=(0, 14))

        top = tk.Frame(main, bg="#f3f6f7")
        top.pack(fill="x", pady=(0, 12))

        tk.Label(
            top, text="난이도", font=("맑은 고딕", 10, "bold"),
            bg="#f3f6f7", fg="#263b3b"
        ).pack(side="left", padx=(0, 6))

        self.difficulty_box = ttk.Combobox(
            top, textvariable=self.difficulty,
            values=["쉬움", "보통", "전문가"],
            width=7, state="readonly"
        )
        self.difficulty_box.pack(side="left")

        tk.Button(
            top, text="새 게임", command=self.new_game,
            font=("맑은 고딕", 10, "bold"), bg="#376e68", fg="white",
            activebackground="#2c5b56", activeforeground="white",
            relief="flat", padx=10, pady=5, cursor="hand2"
        ).pack(side="right")

        stats = tk.Frame(main, bg="#f3f6f7")
        stats.pack(fill="x", pady=(0, 10))

        self.mistake_label = tk.Label(
            stats, text="실수: 0/3", font=("맑은 고딕", 11, "bold"),
            bg="#f3f6f7", fg="#b74747"
        )
        self.mistake_label.pack(side="left")

        self.timer_label = tk.Label(
            stats, text="시간: 00:00", font=("맑은 고딕", 11, "bold"),
            bg="#f3f6f7", fg="#263b3b"
        )
        self.timer_label.pack(side="right")

        self.board_frame = tk.Frame(main, bg="#263b3b", padx=2, pady=2)
        self.board_frame.pack(pady=(0, 13))

        for row in range(9):
            button_row = []
            for col in range(9):
                button = tk.Button(
                    self.board_frame, text="", width=2, height=1,
                    font=("맑은 고딕", 15), bg="white", fg="#263b3b",
                    activebackground="#cde8ff", relief="flat", bd=0,
                    command=lambda r=row, c=col: self.select_cell(r, c),
                    cursor="hand2", takefocus=False
                )
                padx = (1, 4 if col in (2, 5) else 1)
                pady = (1, 4 if row in (2, 5) else 1)
                button.grid(row=row, column=col, padx=padx, pady=pady, ipadx=2, ipady=3)
                button_row.append(button)
            self.cell_buttons.append(button_row)

        self.status_label = tk.Label(
            main, text="칸을 선택한 뒤 숫자를 입력하세요.",
            font=("맑은 고딕", 10), bg="#f3f6f7", fg="#526565"
        )
        self.status_label.pack(pady=(0, 10))

        number_frame = tk.Frame(main, bg="#f3f6f7")
        number_frame.pack(pady=(0, 8))

        for number in range(1, 10):
            button = tk.Button(
                number_frame, text=str(number), width=3,
                font=("맑은 고딕", 12, "bold"), bg="#dceae7", fg="#263b3b",
                activebackground="#c3ddd7", relief="flat", bd=0,
                command=lambda n=number: self.enter_number(n), cursor="hand2"
            )
            button.pack(side="left", padx=2, ipady=5)
            self.number_buttons.append(button)

        bottom = tk.Frame(main, bg="#f3f6f7")
        bottom.pack()

        self.clear_button = tk.Button(
            bottom, text="선택 칸 지우기", command=self.erase_selected,
            font=("맑은 고딕", 10), bg="#e3e7eb", fg="#263b3b",
            relief="flat", padx=10, pady=5, cursor="hand2"
        )
        self.clear_button.pack(side="left", padx=4)

        self.restart_button = tk.Button(
            bottom, text="다시 시작", command=self.restart_game,
            font=("맑은 고딕", 10), bg="#e3e7eb", fg="#263b3b",
            relief="flat", padx=10, pady=5, cursor="hand2"
        )
        self.restart_button.pack(side="left", padx=4)

    def new_game(self):
        self.puzzle, self.solution = make_puzzle(self.difficulty.get())
        self.board = copy.deepcopy(self.puzzle)
        self.mistakes = 0
        self.game_over = False
        self.won = False
        self.selected_cell = None
        self.highlight_number = None
        self.start_time = time.time()
        self.status_label.config(text="칸을 선택한 뒤 숫자를 입력하세요. 숫자를 누르면 같은 숫자들이 강조돼요.", fg="#526565")
        self.set_input_state("normal")
        self.update_grid()
        self.update_stats()

    def restart_game(self):
        if not self.puzzle:
            return
        self.board = copy.deepcopy(self.puzzle)
        self.mistakes = 0
        self.game_over = False
        self.won = False
        self.selected_cell = None
        self.highlight_number = None
        self.start_time = time.time()
        self.status_label.config(text="처음부터 다시 시작합니다.", fg="#526565")
        self.set_input_state("normal")
        self.update_grid()
        self.update_stats()

    def select_cell(self, row, col):
        if self.game_over or self.won:
            return
        self.selected_cell = (row, col)
        if self.board[row][col] != 0:
            # 숫자가 있는 칸을 누르면 같은 숫자들이 한꺼번에 강조됩니다.
            self.highlight_number = self.board[row][col]
        self.update_grid()
        if self.puzzle[row][col] != 0:
            self.status_label.config(text="처음부터 있던 숫자는 바꿀 수 없어요. 같은 숫자도 강조돼요.", fg="#526565")
        else:
            self.status_label.config(text="숫자 버튼이나 키보드 1~9를 누르세요.", fg="#526565")

    def enter_number(self, number):
        if self.game_over or self.won:
            return
        if self.selected_cell is None:
            self.status_label.config(text="먼저 숫자를 넣을 칸을 선택하세요.", fg="#b74747")
            return

        row, col = self.selected_cell
        if self.puzzle[row][col] != 0:
            self.status_label.config(text="처음부터 있던 숫자는 바꿀 수 없어요.", fg="#526565")
            return

        # 같은 칸에 같은 숫자를 다시 입력하면 숫자만 지웁니다.
        # 이미 추가된 오답 횟수는 그대로 유지합니다.
        if self.board[row][col] == number:
            self.board[row][col] = 0
            self.highlight_number = None
            self.status_label.config(text="입력한 숫자를 지웠어요.", fg="#526565")
            self.update_grid()
            self.update_stats()
            return

        self.board[row][col] = number
        # 입력한 숫자와 같은 숫자가 보드 전체에서 강조되도록 합니다.
        self.highlight_number = number

        if number != self.solution[row][col]:
            self.mistakes += 1
            self.status_label.config(
                text=f"틀렸어요! 실수 {self.mistakes}/3회", fg="#b74747"
            )
            self.update_grid()
            self.update_stats()

            if self.mistakes >= 3:
                self.game_over = True
                self.status_label.config(text="게임 오버! 새 게임을 눌러 다시 도전하세요.", fg="#b74747")
                self.set_input_state("disabled")
                self.update_grid()
                messagebox.showinfo("게임 오버", "실수를 3번 해서 게임이 종료됐어요!\n새 게임을 눌러 다시 도전하세요.")
            return

        self.status_label.config(text="정답이에요! 계속 풀어 보세요.", fg="#28705e")
        self.update_grid()
        self.update_stats()

        if self.board == self.solution:
            self.won = True
            elapsed = int(time.time() - self.start_time)
            self.status_label.config(text="축하합니다! 스도쿠를 완성했어요!", fg="#28705e")
            self.set_input_state("disabled")
            messagebox.showinfo("게임 완료", f"스도쿠를 완성했어요!\n걸린 시간: {elapsed // 60:02d}:{elapsed % 60:02d}")

    def erase_selected(self):
        if self.game_over or self.won or self.selected_cell is None:
            return

        row, col = self.selected_cell
        if self.puzzle[row][col] != 0:
            self.status_label.config(text="처음부터 있던 숫자는 지울 수 없어요.", fg="#526565")
            return

        self.board[row][col] = 0
        self.status_label.config(text="선택한 칸을 비웠어요.", fg="#526565")
        self.update_grid()

    def on_key_press(self, event):
        if event.char in "123456789" and event.char:
            self.enter_number(int(event.char))
        elif event.keysym in ("BackSpace", "Delete"):
            self.erase_selected()

    def update_grid(self):
        for row in range(9):
            for col in range(9):
                number = self.board[row][col]
                button = self.cell_buttons[row][col]
                is_fixed = self.puzzle[row][col] != 0
                selected = self.selected_cell == (row, col)

                if number == 0:
                    text = ""
                else:
                    text = str(number)

                # 선택한 칸은 파란색, 같은 숫자들은 밝은 노란색으로 강조합니다.
                if selected:
                    background = "#a8d8ff"
                elif number != 0 and number == self.highlight_number:
                    background = "#ffe66d"
                elif is_fixed:
                    background = "#e3e9ed"
                else:
                    background = "white"

                if number != 0 and not is_fixed and number != self.solution[row][col]:
                    foreground = "#c03939"
                elif is_fixed:
                    foreground = "#263b3b"
                else:
                    foreground = "#2873a5"

                button.config(
                    text=text, bg=background, fg=foreground,
                    font=("맑은 고딕", 15, "bold" if is_fixed or (number != 0 and number == self.highlight_number) else "normal"),
                    disabledforeground=foreground
                )

        # 아래 숫자 버튼에서도 현재 강조 중인 숫자를 표시합니다.
        for number, button in enumerate(self.number_buttons, start=1):
            if number == self.highlight_number:
                button.config(bg="#ffe66d", activebackground="#ffda33")
            else:
                button.config(bg="#dceae7", activebackground="#c3ddd7")

    def update_stats(self):
        self.mistake_label.config(text=f"실수: {self.mistakes}/3")

    def update_timer(self):
        if not self.game_over and not self.won:
            elapsed = int(time.time() - self.start_time)
            self.timer_label.config(text=f"시간: {elapsed // 60:02d}:{elapsed % 60:02d}")
        self.root.after(1000, self.update_timer)

    def set_input_state(self, state):
        for button in self.number_buttons:
            button.config(state=state)
        self.clear_button.config(state=state)


if __name__ == "__main__":
    window = tk.Tk()
    game = SudokuGame(window)
    window.mainloop()
