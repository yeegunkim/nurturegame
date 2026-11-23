# -*- coding: utf-8 -*-
"""픽셀아트 배경 이미지 + 실제 Pygame GUI로 만든 승급 스토리 화면.

중요: scenario_art/*.png에는 글자, 버튼, 선택지가 없습니다.
배경은 저해상도 PNG를 NEAREST(정수 픽셀 확대)로 표시하고,
모든 대사/스탯/버튼/결과 연출은 이 파이썬 소스가 직접 그립니다.
"""
import json
import math
from pathlib import Path
import pygame
from career_state import CAREER, RANK_NAMES, get_status, format_won

BG = (18, 22, 44)
OUTLINE = (10, 11, 30)
NAVY = (32, 39, 82)
PURPLE = (76, 61, 153)
SKY = (103, 155, 221)
CREAM = (253, 238, 194)
WHITE = (255, 250, 236)
GOLD = (255, 204, 71)
PINK = (255, 137, 160)
GREEN = (127, 224, 148)
RED = (239, 98, 107)


class CareerStoryUI:
    """메인 Game 객체에서 StoryUI(...), .open(), .handle(), .draw() 호출."""

    def __init__(self, folder, size, on_attempt, font_small, font_medium, font_big):
        self.folder = Path(folder)
        self.w, self.h = size
        self.on_attempt = on_attempt
        with open(self.folder / 'scenario_events.json', encoding='utf-8') as fp:
            self.scenarios = json.load(fp)
        # 실시간 한글 폰트를 지원합니다. 이미지에 한글을 굽지 않습니다.
        self.f_small = self._font(17, font_small)
        self.f_medium = self._font(22, font_medium, True)
        self.f_big = self._font(29, font_big, True)
        self.f_story = self._font(23, font_medium)
        self.f_tiny = self._font(15, font_small)
        self.art = {}
        for job, item in self.scenarios.items():
            path = self.folder / item['image']
            if path.exists():
                img = pygame.image.load(str(path)).convert()
                # 원래 챕터 이미지가 있으면 기존 화면 그대로 표시.
                self.art[job] = pygame.transform.scale(img, (self.w, 376))
            else:
                # scenario_art는 업로드되지 않았으므로 업로드된 교수님 사진으로만 대체.
                portrait_path = self.folder / 'PixelProfessorPortrait.png'
                canvas = pygame.Surface((self.w, 376))
                canvas.fill((32, 39, 82))
                if portrait_path.exists():
                    portrait = pygame.image.load(str(portrait_path)).convert_alpha()
                    scale = min(630 / portrait.get_width(), 355 / portrait.get_height())
                    portrait = pygame.transform.scale(portrait,
                                  (max(1, int(portrait.get_width()*scale)),
                                   max(1, int(portrait.get_height()*scale))))
                    canvas.blit(portrait, portrait.get_rect(center=(self.w//2, 188)))
                self.art[job] = canvas

        self.active = False
        self.job = '학부생'
        self.page = 0
        self.phase = 'intro'  # intro, rolling, success, failure, blocked
        self.page_at = 0
        self.roll_until = 0
        self.result = None
        self.message = ''
        self.status_cache = {}
        self.status_cache_until = 0
        self.next_btn = pygame.Rect(38, 651, 504, 56)
        self.later_btn = pygame.Rect(560, 651, 502, 56)
        self.close_btn = pygame.Rect(1045, 13, 41, 40)
        self.dialogue_rect = pygame.Rect(24, 457, 1052, 182)

    @staticmethod
    def _font(size, fallback, bold=False):
        for name in ('nanumgothiccoding', 'nanumgothic', 'malgungothic',
                     'nanumsquare', 'applegothic', 'gulim', 'dotum'):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                try:
                    return pygame.font.Font(path, size)
                except (OSError, pygame.error):
                    pass
        return fallback

    def open(self, status=None):
        status = status or get_status()
        self.job = status['직책']
        self.phase = 'intro'
        self.page = 0
        self.page_at = pygame.time.get_ticks()
        self.result = None
        self.message = ''
        self.status_cache = status
        self.status_cache_until = 0
        self.active = True

    def _status(self):
        now = pygame.time.get_ticks()
        if now >= self.status_cache_until:
            self.status_cache = get_status()
            self.status_cache_until = now + 300
        return self.status_cache

    def _pages(self):
        entry = self.scenarios[self.job]
        if self.phase in ('intro', 'success', 'failure'):
            return entry[self.phase]
        if self.phase == 'blocked':
            return [{'speaker': '진로 상담', 'text': self.message}]
        return [{'speaker': '합격 발표', 'text': '심사위원들이 결과를 검토하고 있다... 운명을 가르는 순간!'}]

    def _finish_roll(self):
        if self.active and self.phase == 'rolling' and pygame.time.get_ticks() >= self.roll_until:
            self.phase = 'success' if self.result['성공'] else 'failure'
            self.page = 0
            self.page_at = pygame.time.get_ticks()

    def _advance(self):
        self._finish_roll()
        if self.phase == 'rolling':
            return
        pages = self._pages()
        current = pages[self.page]['text']
        elapsed = pygame.time.get_ticks() - self.page_at
        # 대사 출력 중 클릭 = 대사 즉시 펼치기(다음 페이지가 아님).
        if self.phase in ('intro', 'success', 'failure') and elapsed < len(current) * 18:
            self.page_at = pygame.time.get_ticks() - len(current) * 18
            return
        if self.page < len(pages) - 1:
            self.page += 1
            self.page_at = pygame.time.get_ticks()
            return
        if self.phase == 'intro' and self.job != '일본 진출 교수':
            self._attempt()
        else:
            self.active = False

    def _attempt(self):
        result = self.on_attempt()
        if result is None:
            return
        self.result = result
        self.page = 0
        self.page_at = pygame.time.get_ticks()
        self.status_cache_until = 0
        if not result['시도함']:
            self.phase = 'blocked'
            self.message = result['내용']
        else:
            self.phase = 'rolling'
            self.roll_until = pygame.time.get_ticks() + 1550

    def handle(self, event):
        if not self.active:
            return True
        self._finish_roll()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.phase != 'rolling':
                    self.active = False
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_RIGHT):
                self._advance()
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase == 'rolling':
                return True
            if self.close_btn.collidepoint(event.pos) or self.later_btn.collidepoint(event.pos):
                self.active = False
            elif self.next_btn.collidepoint(event.pos) or self.dialogue_rect.collidepoint(event.pos):
                self._advance()
            return True
        return True

    def _pixel_box(self, surf, rect, fill, rim=WHITE, inset=PURPLE, shadow=True):
        """모서리 둥글림 없는 픽셀 게임형 이중 테두리 패널."""
        r = pygame.Rect(rect)
        if shadow:
            pygame.draw.rect(surf, OUTLINE, r.move(5, 6))
        pygame.draw.rect(surf, OUTLINE, r)
        pygame.draw.rect(surf, rim, r.inflate(-6, -6))
        pygame.draw.rect(surf, inset, r.inflate(-12, -12))
        pygame.draw.rect(surf, fill, r.inflate(-18, -18))
        # 두꺼운 블록 형태의 코너 장식
        for x, y in [(r.left, r.top), (r.right-7, r.top),
                     (r.left, r.bottom-7), (r.right-7, r.bottom-7)]:
            pygame.draw.rect(surf, OUTLINE, (x, y, 7, 7))

    def _text(self, surf, s, x, y, font=None, color=WHITE, anchor='topleft'):
        font = font or self.f_medium
        # AA=false로 비트맵 같은 가장자리로 렌더링.
        rendered = font.render(str(s), False, color)
        surf.blit(rendered, rendered.get_rect(**{anchor: (x, y)}))

    def _button(self, surf, rect, name, color, enabled=True):
        hovering = enabled and rect.collidepoint(pygame.mouse.get_pos())
        fill = tuple(min(255, c+22) for c in color) if hovering else color
        if not enabled:
            fill = (72, 75, 102)
        self._pixel_box(surf, rect, fill, CREAM if hovering else WHITE, OUTLINE)
        self._text(surf, name, rect.centerx, rect.centery - 2,
                   self.f_medium, WHITE if enabled else (171, 168, 190), 'center')

    def _wrap(self, content, font, width):
        lines = []
        for part in content.split('\n'):
            line = ''
            for c in part:
                if line and font.size(line+c)[0] > width:
                    lines.append(line.strip())
                    line = c
                else:
                    line += c
            lines.append(line.strip())
        return lines

    def draw(self, surf):
        if not self.active:
            return
        self._finish_roll()
        now = pygame.time.get_ticks()
        entry = self.scenarios[self.job]
        conf = CAREER[RANK_NAMES.index(self.job)]
        status = self._status()
        surf.fill(BG)
        # 이미지(캐릭터/연구실)와 GUI(텍스트/버튼)를 엄격히 분리.
        surf.blit(self.art[self.job], (0, 79))
        # 이야기 심사 중 픽셀 파티클, 실패 시 어두운 배경, 성공 시 금빛 입자.
        if self.phase in ('rolling', 'success', 'failure'):
            dim = pygame.Surface((self.w, 376), pygame.SRCALPHA)
            dim.fill((14, 13, 38, 100 if self.phase == 'failure' else 35))
            surf.blit(dim, (0,79))
            for i in range(19):
                x = (i*181 + int(now*.055)) % self.w
                y = 96 + ((i*67 + int(now*.035)) % 320)
                k = 5 if self.phase == 'success' else 4
                color = GOLD if self.phase == 'success' else (SKY if self.phase == 'rolling' else RED)
                pygame.draw.rect(surf, color, (x, y, k, k))

        # 정보 HUD는 전부 실제 Pygame 도형과 글씨.
        pygame.draw.rect(surf, OUTLINE, (0, 0, self.w, 79))
        pygame.draw.rect(surf, NAVY, (4, 4, self.w-8, 70))
        pygame.draw.rect(surf, GOLD, (4, 73, self.w-8, 5))
        self._text(surf, '교수님 키우기', 20, 16, self.f_big, GOLD)
        self._text(surf, '직책 : ' + status['직책'], 287, 24, self.f_medium)
        self._text(surf, '연구비  ' + format_won(status['돈']), 532, 24, self.f_medium, WHITE)
        self._text(surf, '멘탈 ' + str(status['멘탈']), 842, 26, self.f_medium, PINK)
        self._pixel_box(surf, self.close_btn, RED, shadow=False)
        self._text(surf, 'X', self.close_btn.centerx, self.close_btn.centery-2,
                   self.f_medium, WHITE, 'center')

        # 커리어 챕터 / 오른쪽 상금 정보.
        self._pixel_box(surf, (18, 98, 654, 70), NAVY, GOLD, OUTLINE)
        self._text(surf, entry['chapter'], 43, 115, self.f_big, WHITE)
        target = conf['승급대상']
        self._pixel_box(surf, (18, 178, 332, 48), PURPLE, WHITE, OUTLINE)
        change = self.job + ('  →  ' + target if target else ' / FINAL')
        self._text(surf, change, 32, 187, self.f_medium, GOLD)
        if target:
            panel = pygame.Rect(776, 238, 300, 205)
            self._pixel_box(surf, panel, NAVY, WHITE, OUTLINE)
            rows = [
                ('승급 비용', format_won(conf['참가비']), GOLD),
                ('성공 확률', f"{conf['확률']*100:.0f}%", GREEN),
                ('성공 보너스', format_won(conf['성공보너스']), GOLD),
                ('다음 보상', 'x' + str(CAREER[RANK_NAMES.index(self.job)+1]['배율']), PINK),
            ]
            for j, (label,value,color) in enumerate(rows):
                y = panel.y + 23 + j*43
                self._text(surf, label, panel.x+22, y, self.f_small, WHITE)
                self._text(surf, value, panel.right-20, y, self.f_small, color, 'topright')
                if j != len(rows)-1:
                    pygame.draw.rect(surf, (65, 69, 118),
                                     (panel.x+18, y+31, panel.w-36, 2))

        # 대사창: 타이핑 효과 + 진행 상태.
        self._pixel_box(surf, self.dialogue_rect, CREAM, WHITE, PURPLE)
        pygame.draw.rect(surf, OUTLINE, (42, 469, 225, 40))
        pygame.draw.rect(surf, PURPLE, (48, 475, 213, 28))
        pages = self._pages()
        current = pages[self.page]
        self._text(surf, current['speaker'], 58, 476, self.f_medium)
        self._text(surf, f"{self.page+1:02d} / {len(pages):02d}", 1046, 479,
                   self.f_small, NAVY, 'topright')
        words = current['text']
        if self.phase == 'rolling':
            words += '   ' + '■' * (1+(now//270)%4)
        elif self.phase in ('intro', 'success', 'failure'):
            words = words[:max(0, (now-self.page_at)//18)]
        for i, line in enumerate(self._wrap(words, self.f_story, 960)[:3]):
            self._text(surf, line, 52, 516+i*31, self.f_story, NAVY)

        if self.phase == 'success':
            footer, c = '★★ 승급 성공!  다음 미니게임부터 상금 배율 증가 ★★', (39, 121, 58)
        elif self.phase == 'failure':
            footer, c = '승급 실패!  연구비 손실 + 멘탈 -25  |  다시 도전할 수 있습니다', (170, 45, 60)
        elif self.phase == 'rolling':
            footer, c = '심사 진행 중... 판정이 완료되면 결과가 공개됩니다!', PURPLE
        else:
            footer, c = 'ENTER / SPACE / 대사창 클릭 : 다음 이야기     ESC : 원룸으로', PURPLE
        self._text(surf, footer, 54, 607, self.f_tiny, c)

        # 클릭 가능한 실물 버튼은 이미지에 존재하지 않습니다.
        if self.phase == 'rolling':
            self._button(surf, self.next_btn, '심사 중...', PURPLE, False)
            self._button(surf, self.later_btn, '결과 발표 대기', NAVY, False)
        elif self.phase == 'intro' and self.job != '일본 진출 교수' and self.page == len(pages)-1:
            self._button(surf, self.next_btn, '▶ 승급 심사에 도전한다', (130, 78, 181))
            self._button(surf, self.later_btn, '◆ 조금 더 준비한다', (66, 112, 177))
        elif self.page == len(pages)-1 and self.phase != 'intro':
            self._button(surf, self.next_btn, '▶ 결과 확인 / 원룸 복귀', (130, 78, 181))
            self._button(surf, self.later_btn, '◆ 닫기', (66, 112, 177))
        elif self.phase == 'blocked':
            self._button(surf, self.next_btn, '▶ 원룸으로 복귀', (130, 78, 181))
            self._button(surf, self.later_btn, '◆ 나중에 도전하기', (66, 112, 177))
        else:
            self._button(surf, self.next_btn, '▶ 다음 이야기', (130, 78, 181))
            self._button(surf, self.later_btn, '◆ 원룸으로 돌아가기', (66, 112, 177))
