from random import *
import copy
import json
from PyQt6 import uic
from PyQt6.QtWidgets import QWidget, QDialog, QMessageBox, QLabel, QGraphicsOpacityEffect
from PyQt6.QtMultimedia import QSoundEffect
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import QUrl, QTimer, QPropertyAnimation, QEasingCurve
from paths import resource_path

from database import create_save, update_save


with open(resource_path('json/replicas.json'), 'r', encoding='utf-8') as f:
    REPLICAS = json.load(f)

with open(resource_path('json/characters.json'), 'r', encoding='utf-8') as f:
    CHARACTERS = json.load(f)

with open(resource_path('json/health.json'), 'r', encoding='utf-8') as f:
    HEALTH_STAGES = json.load(f)

with open(resource_path('json/tasks.json'), 'r', encoding='utf-8') as f:
    TASKS = json.load(f)

with open(resource_path('json/deep.json'), 'r', encoding='utf-8') as f:
    DEEP = json.load(f)

with open(resource_path('json/timers.json'), 'r', encoding='utf-8') as f:
    TIMERS = json.load(f)

STATES = {'Спокоен': 80, 'Напряжён': 90, 'Встревожен': 110, 'Охвачен паникой': 140, 'Объятый паникой': 200}
BASE_PRESSURE = {'1': 114, '2': 118, '3': 120, '4': 115}

SAVE_STAGES = {"1", "2", "7", "10", "15", "20", "27", "30", "33"}


class HumanStatisticWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(resource_path('ui/human_statistic.ui'), self)


class TextWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(resource_path('ui/text_window.ui'), self)


class InfoWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(resource_path('ui/info_window.ui'), self)


class GameWindow(QWidget):
    def __init__(self, main_window=None, player_name="", save_data=None):
        super().__init__()
        uic.loadUi(resource_path('ui/game_window.ui'), self)

        self._done_events = set()
        self.player_name = player_name
        self.stage = "1"
        self.current_human_id = None
        self.pulse = {'1': 73, '2': 68, '3': 80, '4': 90}
        self.depth = {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0}
        self.pressure = copy.deepcopy(BASE_PRESSURE)
        self.flag_hidden = [False, False]
        self.save_id = None
        self._alive = {'1': True, '2': True, '3': True, '4': True}
        self._hidden_msg_buttons = set()
        self._active = True
        self._transition_pending = False

        self.main_menu = main_window

        self.statistic_window = HumanStatisticWindow(self)
        self.text_window = TextWindow(self)
        self.info_window = InfoWindow(self)

        self.click_sound = QSoundEffect()
        self.click_sound.setSource(QUrl.fromLocalFile(resource_path("sfx/click.wav")))
        self.click_sound.setVolume(0.5)

        self.show_btn_sound = QSoundEffect()
        self.show_btn_sound.setSource(QUrl.fromLocalFile(resource_path("sfx/alert.wav")))
        self.show_btn_sound.setVolume(0.3)

        self.bg_sound = QSoundEffect()
        self.bg_sound.setSource(QUrl.fromLocalFile(resource_path("sfx/background.wav")))
        self.bg_sound.setVolume(0.05)
        self.bg_sound.setLoopCount(999999)

        self.heartbeat = QSoundEffect()
        self.heartbeat.setSource(QUrl.fromLocalFile(resource_path("sfx/heartbeat.wav")))
        self.heartbeat.setVolume(1.0)

        self.countdown = QSoundEffect()
        self.countdown.setSource(QUrl.fromLocalFile(resource_path("sfx/countdown.wav")))
        self.countdown.setVolume(0.2)

        self.ending_sound = QSoundEffect()
        self.ending_sound.setSource(QUrl.fromLocalFile(resource_path("sfx/bad-ending.wav")))
        self.ending_sound.setVolume(0.5)
        self.ending_sound.setLoopCount(999999)

        self.ending_window = QWidget()
        self.ending_window.setWindowTitle("...")
        self.ending_window.resize(750, 525)
        self.ending_window.setMaximumSize(750, 525)
        self.ending_window.setMinimumSize(750, 525)

        self.ending_window.black = QLabel(self.ending_window)
        self.ending_window.black.setGeometry(0, 0, 750, 525)
        self.ending_window.black.setScaledContents(True)
        self.ending_window.black.setPixmap(QPixmap(resource_path("ui/textures/black.png")))

        self.ending_window.label = QLabel(self.ending_window)
        self.ending_window.label.setGeometry(0, 0, 750, 525)
        self.ending_window.label.setScaledContents(True)

        self.deep_5.setVisible(False)
        self.text_window.label_timer.setVisible(False)

        self.btn_human_1.clicked.connect(self.human)
        self.btn_human_2.clicked.connect(self.human)
        self.btn_human_3.clicked.connect(self.human)
        self.btn_human_4.clicked.connect(self.human)

        self.btn_text_1.clicked.connect(self.message)
        self.btn_text_2.clicked.connect(self.message)
        self.btn_text_3.clicked.connect(self.message)
        self.btn_text_4.clicked.connect(self.message)

        self.btn_pause.clicked.connect(self.confirm_exit)
        self.btn_info.clicked.connect(self.information)

        self.text_window.btn_ans_1.clicked.connect(self.on_choice)
        self.text_window.btn_ans_2.clicked.connect(self.on_choice)
        self.text_window.btn_ans_1.setVisible(False)
        self.text_window.btn_ans_2.setVisible(False)

        self.about_text = self.statistic_window.about.text()
        self.health_text = self.statistic_window.health.text()
        self.info_text = self.info_window.info_text.text()

        if save_data is not None:
            self._apply_save_data(save_data)

        self.health = {}
        self.apply_health_stages()
        self.update_tasks()
        self.information()

        if save_data is not None:
            self._restore_after_load(save_data)

        self.current_stage.setText(self.stage)

        self.save_game()

    def _apply_save_data(self, data):
        self.save_id = data["save_id"]
        self.player_name = data["player_name"]
        self.stage = data["stage"]
        self.current_human_id = data["current_human_id"]
        self.flag_hidden = data["flag_hidden"]
        self._done_events = set(data["done_events"])
        self._hidden_msg_buttons = set(data["hidden_btns"])

        for cid in data["pulse"]:
            self.pulse[cid] = data["pulse"][cid]
            self.pressure[cid] = data["pressure"][cid]
            self.depth[cid] = data["depth"][cid]
            self._alive[cid] = data["alive"][cid]

    def _restore_after_load(self, data):
        self.deep_5.setVisible(data["deep_5_visible"])

        for cid, alive in data["alive"].items():
            if not alive:
                btn = getattr(self, f"btn_human_{cid}")
                btn.setEnabled(False)
                if cid == "3":
                    self.deep_3.setVisible(False)

        self.show_buttons_for_stage()
        for name in self._hidden_msg_buttons:
            getattr(self, name).hide()

        self.update_deep()
        self.update_depth()
        self.refresh_human()
        self.update_tasks()
        self.current_stage.setText(self.stage)

    def save_game(self):
        if self.stage not in SAVE_STAGES:
            return

        if self.save_id is None:
            self.save_id = create_save(
                player_name=self.player_name,
                stage=self.stage,
                pulse=self.pulse,
                pressure=self.pressure,
                depth=self.depth,
                alive_flags=self._alive,
                current_human_id=self.current_human_id,
                deep_5_visible=self.deep_5.isVisible(),
                flag_hidden=self.flag_hidden,
                done_events=self._done_events,
                hidden_btns=self._hidden_msg_buttons,
            )
        else:
            update_save(
                self.save_id,
                stage=self.stage,
                current_human_id=self.current_human_id,
                deep_5_visible=self.deep_5.isVisible(),
                flag_hidden=self.flag_hidden,
                done_events=self._done_events,
                hidden_btns=self._hidden_msg_buttons,
                pulse=self.pulse,
                pressure=self.pressure,
                depth=self.depth,
                alive=self._alive,
            )

    def shutdown(self):
        self._active = False
        self.bg_sound.stop()
        self.countdown.stop()
        self.heartbeat.stop()
        self.ending_sound.stop()
        self.close_dialogs()

    def set_volume(self, music, sfx):
        self.bg_sound.setVolume(0.05 * music / 100)
        self.show_btn_sound.setVolume(0.3 * sfx / 100)
        self.click_sound.setVolume(0.5 * sfx / 100)
        self.countdown.setVolume(0.2 * sfx / 100)
        self.ending_sound.setVolume(0.5 * music / 100)
        self.heartbeat.setVolume(1.0 * sfx / 100)

    def confirm_exit(self):
        reply = QMessageBox.question(
            self,
            "Подтверждение",
            "Выйти в главное меню?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._active = False
            self.bg_sound.stop()
            self.countdown.stop()
            self.heartbeat.stop()
            self.ending_sound.stop()
            self.main_menu.show()
            self.hide()
            self.close_dialogs()

    def close_dialogs(self):
        if hasattr(self, 'photo_window') and self.photo_window.isVisible():
            self.photo_window.close()
        if self.text_window.isVisible():
            self.text_window.close()
        if self.statistic_window.isVisible():
            self.statistic_window.close()
        if self.info_window.isVisible():
            self.info_window.close()

    def message(self):
        self.click_sound.play()

        btn = self.sender()
        char_id = btn.objectName()[-1]

        stage_data = REPLICAS.get(self.stage, {})
        data = stage_data.get(char_id)
        if data is None:
            return

        self.run_message_event()
        self.text_window.btn_ans_1.setVisible(False)
        self.text_window.btn_ans_2.setVisible(False)

        self.text_window.setWindowTitle(f'Новое сообщение!')
        self.text_window.msg_from.setText(f'От: {CHARACTERS[char_id]["name"]}')
        self.text_window.msg.setText(data["text"])
        self.text_window.show()

        if data.get("choices") is not None:
            delay = 0 if getattr(self, "_auto_click", False) else TIMERS.get(self.stage, 0)
            self._schedule_stage_advance(delay=delay)
            self.text_window.btn_ans_1.setText(data["choices"][0]["text"])
            self.text_window.btn_ans_2.setText(data["choices"][1]["text"])
            self.text_window.btn_ans_1.setVisible(True)
            self.text_window.btn_ans_2.setVisible(True)
            self.current_msg_btn = [btn, data]
        else:
            btn.hide()
            self._hidden_msg_buttons.add(btn.objectName())
            self._schedule_stage_advance()

    def update_stage(self, next_stage=None):
        if next_stage in ("39A", "39K") and self.stage in ("39A", "39K"):
            return
        any_visible = any(
            getattr(self, f'btn_text_{i}').isVisible() for i in range(1, 5)
        )
        if next_stage:
            self.stage = next_stage
            self._hidden_msg_buttons = set()
            self.show_buttons_for_stage()
            self.apply_health_stages()
            self.update_tasks()
            self.update_deep()
            self.update_pulse()
            self.update_depth()
            self.refresh_human()

            self.current_stage.setText(self.stage)

            if REPLICAS.get(self.stage, {}).get("SKIP"):
                return self.update_stage(REPLICAS[self.stage]["SKIP"])

            self.run_stage_event()
            self.save_game()

            return
        if not any_visible:
            self.stage = str(int(self.stage) + 1)
            self._hidden_msg_buttons = set()
            self.show_buttons_for_stage()
            self.apply_health_stages()
            self.update_tasks()
            self.update_deep()
            self.update_pulse()
            self.update_depth()
            self.refresh_human()

        self.current_stage.setText(self.stage)

        if REPLICAS.get(self.stage, {}).get("SKIP"):
            return self.update_stage()

        self.run_stage_event()
        self.save_game()

    def on_choice(self):
        if self._transition_pending:
            return

        self.text_window.btn_ans_1.setVisible(False)
        self.text_window.btn_ans_2.setVisible(False)

        btn_idx = int(self.sender().objectName()[-1]) - 1
        self.current_msg_btn[0].hide()
        self._hidden_msg_buttons.add(self.current_msg_btn[0].objectName())
        next_stage = self.current_msg_btn[1]["choices"][btn_idx].get("next")
        self.text_window.close()

        delay = 0 if getattr(self, "_auto_click", False) else TIMERS.get(self.stage, 0)
        self._schedule_stage_advance(next_stage, delay)

    def _schedule_stage_advance(self, next_stage=None, delay=None):
        if self._transition_pending:
            return
        if delay is None:
            delay = TIMERS.get(self.stage, 0)

        if delay <= 0:
            self.update_stage(next_stage)
            return

        self._transition_pending = True

        def _advance():
            if not self._active:
                return
            self._transition_pending = False
            self.update_stage(next_stage)

        QTimer.singleShot(delay, _advance)

    def show_buttons_for_stage(self):
        stage_data = REPLICAS.get(self.stage, {})

        if stage_data.get('SKIP', None) is None:
            self.show_btn_sound.play()

        for i in range(1, 5):
            btn = getattr(self, f"btn_text_{i}")
            btn.setVisible(str(i) in stage_data)

    def information(self):
        self.info_window.setWindowTitle('Основная информация')

        change = self.info_text
        change = change.replace('{name}', self.player_name)
        self.info_window.info_text.setText(change)

        self.info_window.show()
        self.info_window.raise_()
        self.info_window.activateWindow()

    def human(self):
        self.click_sound.play()

        char_id = self.sender().objectName()[-1]
        self.current_human_id = char_id

        self.statistic_window.setWindowTitle('Статистика')
        self.fill_human(char_id)
        self.statistic_window.show()
        self.statistic_window.raise_()
        self.statistic_window.activateWindow()

    def fill_human(self, char_id):
        character = CHARACTERS[char_id]
        self.statistic_window.from_who.setText(character["name"])

        changes = self.about_text
        age = character["age"]
        gender = character["gender"]
        bonus = character["bonus"]

        changes = changes.replace('{age}', age)
        changes = changes.replace('{gender}', gender)
        changes = changes.replace('{bonus}', bonus)
        self.statistic_window.about.setText(changes)

        changes = self.health_text

        for state in STATES:
            if self.pulse[char_id] == "Error":
                changes = changes.replace('{state}', "Err?r")
                break
            if self.pulse[char_id] < STATES[state]:
                changes = changes.replace('{state}', state)
                break

        changes = changes.replace('{pulse}', str(self.pulse[char_id]))
        changes = changes.replace('{pressure}', f"{self.get_pressure(char_id)}кПа")
        self.statistic_window.health.setText(changes)

    def refresh_human(self):
        if self.current_human_id and self.statistic_window.isVisible():
            self.fill_human(self.current_human_id)

    def apply_health_stages(self):
        change = HEALTH_STAGES.get(self.stage, {})
        for idx, changes in change.items():
            if idx not in self.health:
                self.health[idx] = {}
            self.health[idx].update(changes)

    def update_pulse(self):
        for char_id in HEALTH_STAGES.get(self.stage, {}):
            if self.pulse.get(char_id) == 'Error':
                continue
            self.pulse[char_id] += int(HEALTH_STAGES[self.stage][char_id]['pulse'])

    def update_tasks(self):
        task = TASKS.get(self.stage, {})
        self.current_tasks_label.setText('\n> '.join(task.get("tasks", "-")))

    def update_deep(self):
        current_deep = DEEP.get(self.stage, None)
        if current_deep is None:
            return

        for idx in current_deep:
            current = getattr(self, f'deep_{idx}')
            g = current.geometry()
            x, y, w, h = g.x(), g.y(), g.width(), g.height()
            y = 160 + current_deep[idx] // 2
            current.setGeometry(x, y, w, h)

    def get_pressure(self, char_id):
        if self.pressure[char_id] == "Error":
            return "E?r0r "
        return self.pressure[char_id] + self.depth[char_id] // 25

    def update_depth(self):
        current = DEEP.get(self.stage, {})
        for char_id, d in current.items():
            self.depth[char_id] = d

    def show_next(self, pixmaps, index, label, stage):
        if not self._active:
            return
        if self.stage != stage:
            return

        if index >= len(pixmaps):
            return

        if index == len(pixmaps) - 1:
            QTimer.singleShot(1250, self.event_33)

        label.setPixmap(pixmaps[index])
        QTimer.singleShot(2500, lambda: self.show_next(pixmaps, index + 1, label, stage))

    def run_stage_event(self):
        if self.stage in self._done_events:
            return
        self._done_events.add(self.stage)

        event = getattr(self, f'event_stage_{self.stage}', None)
        if event is not None:
            event()

    def run_message_event(self):
        event = getattr(self, f'event_message_stage_{self.stage}', None)
        if event is not None:
            event()

    def event_stage_12(self):
        self.deep_5.setVisible(True)

    def event_stage_14(self):
        self.deep_5.setVisible(False)

    def event_stage_17(self):
        self.btn_human_3.setEnabled(False)
        self.deep_3.setVisible(False)
        self.pressure['3'] = 'Error'
        self.pulse['3'] = 'Error'
        self._alive['3'] = False
        self.refresh_human()

    def event_stage_29(self):
        self.btn_human_2.setEnabled(False)
        self.pressure['2'] = 'Error'
        self.pulse['2'] = 'Error'
        self._alive['2'] = False
        self.refresh_human()

    def event_stage_31(self):
        self.photo_window = QWidget()
        self.photo_window.setWindowTitle("Фото")
        self.photo_window.resize(500, 350)
        self.photo_window.setMaximumSize(500, 350)
        self.photo_window.setMinimumSize(500, 350)

        self.photo_window.label = QLabel(self.photo_window)
        self.photo_window.label.setGeometry(0, 0, 500, 350)
        self.photo_window.label.setScaledContents(True)
        self.photo_window.label.setPixmap(QPixmap(resource_path("ui/textures/arrow.png")))

        self.photo_window.show()
        self.photo_window.raise_()
        self.photo_window.activateWindow()

    def event_stage_32(self):
        if hasattr(self, 'photo_window'):
            self.photo_window.hide()

    def event_stage_32a(self):
        if hasattr(self, 'photo_window'):
            self.photo_window.label.setPixmap(QPixmap(resource_path("ui/textures/rope.png")))
            self.photo_window.show()
            self.photo_window.raise_()

    def event_message_stage_33(self):
        if hasattr(self, 'photo_window'):
            self.photo_window.hide()
        self.bg_sound.setVolume(self.bg_sound.volume() / 2)

        self.heartbeat.play()

        pixmaps = [
            QPixmap(resource_path("ui/textures/3.png")),
            QPixmap(resource_path("ui/textures/2.png")),
            QPixmap(resource_path("ui/textures/1.png"))
        ]
        self.text_window.label_timer.setVisible(True)
        self.show_next(pixmaps, 0, self.text_window.label_timer, self.stage)

    def event_33(self):
        if not self._active:
            return
        self._auto_click = True
        self.text_window.btn_ans_1.click()
        self._auto_click = False
        self.text_window.label_timer.setVisible(False)
        self.bg_sound.setVolume(self.bg_sound.volume() * 2)

    def _auto_click_text(self, idx):
        self._auto_click = True
        getattr(self, f"btn_text_{idx}").click()
        self._auto_click = False

    def event_stage_34A(self):
        self.text_window.label_timer.setVisible(False)
        self.heartbeat.stop()
        self.btn_human_1.setEnabled(False)
        self.pressure['1'] = 'Error'
        self.pulse['1'] = 'Error'
        self._alive['1'] = False
        self.refresh_human()

    def event_stage_37A(self):
        self.bg_sound.stop()
        self.countdown.play()

        QTimer.singleShot(2000, lambda: self._auto_click_text(4))

        self.deep_5.setVisible(True)
        self.deep_5_up_A(125, 100)
        QTimer.singleShot(2000, self.btn_text_4.click)
        QTimer.singleShot(6000, self.event_click_check)

    def event_click_check(self):
        if not self._active:
            return
        if self.flag_hidden[1] == False:
            self.text_window.btn_ans_1.click()

    def deep_5_up_A(self, end, speed):
        if not self._active:
            return
        if self.deep_5.geometry().y() <= 119:
            self.update_stage("39A")
            return
        if end == 0:
            self.flag_hidden[0] = True
            if all(self.flag_hidden):
                self.deep_5_up_A(166, 36)
                self.flag_hidden = [False, False]
            return

        if end % 20 == 0:
            g = self.geometry()
            x, y, w, h = g.x(), g.y(), g.width(), g.height()
            self.fill_human(f'{randint(1, 4)}')
            self.statistic_window.show()
            x = randint(x - 200, x + w // 3 - 400)
            y = randint(y, h)
            self.statistic_window.setGeometry(x, y, 400, 300)
            self.statistic_window.raise_()

        current = getattr(self, f'btn_human_{randint(1, 4)}')
        g = current.geometry()
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        x += randint(-3, 3)
        y += randint(-3, 3)
        current.setGeometry(x, y, w, h)

        g = self.btn_info.geometry()
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        x += randint(-3, 3)
        y += randint(-3, 3)
        self.btn_info.setGeometry(x, y, w, h)

        g = self.deep_5.geometry()
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        y -= 1
        self.deep_5.setGeometry(x, y, w, h)

        self.current_tasks_label.setText(f'Оно приближается к Вам.\n{(y - 119) * 110 // 17}')
        QTimer.singleShot(speed, lambda: self.deep_5_up_A(end - 1, speed))

    def event_stage_38A(self):
        self.flag_hidden[1] = True
        if all(self.flag_hidden):
            self.deep_5_up_A(166, 36)
            self.flag_hidden = [False, False]

    def event_stage_39A(self):
        if not self._active:
            return
        self.statistic_window.hide()
        self.ending_window.show()
        self.hide()
        QTimer.singleShot(7000, self.ending_sound.play)
        QTimer.singleShot(15000, self.event_stage_39A_1)

    def event_stage_39A_1(self):
        self.ending_window.label.setPixmap(QPixmap(resource_path("ui/textures/artem.png")))

        self.fade_effect = QGraphicsOpacityEffect(self.ending_window.label)
        self.ending_window.label.setGraphicsEffect(self.fade_effect)

        self.fade_anim = QPropertyAnimation(self.fade_effect, b"opacity")
        self.fade_anim.setDuration(15000)
        self.fade_anim.setStartValue(0.0)
        self.fade_anim.setEndValue(1.0)
        self.fade_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.fade_anim.start()

        self.ending_window.show()

    def event_stage_34K(self):
        self.text_window.label_timer.setVisible(False)
        self.heartbeat.stop()
        self.btn_human_4.setEnabled(False)
        self.pressure['4'] = 'Error'
        self.pulse['4'] = 'Error'
        self._alive['4'] = False
        self.refresh_human()

    def event_stage_37K(self):
        self.bg_sound.stop()
        self.countdown.play()

        self.deep_5.setVisible(True)
        self.deep_5_up_K(125, 100)
        QTimer.singleShot(2000, self.btn_text_1.click)
        QTimer.singleShot(6000, self.event_click_check)

    def deep_5_up_K(self, end, speed):
        if not self._active:
            return
        if self.deep_5.geometry().y() <= 119:
            self.update_stage("39K")
            return
        if end == 0:
            self.flag_hidden[0] = True
            if all(self.flag_hidden):
                self.deep_5_up_K(166, 36)
                self.flag_hidden = [False, False]
            return

        if end % 20 == 0:
            g = self.geometry()
            x, y, w, h = g.x(), g.y(), g.width(), g.height()
            self.fill_human(f'{randint(1, 4)}')
            self.statistic_window.show()
            x = randint(x - 200, x + w // 3 - 400)
            y = randint(y, h)
            self.statistic_window.setGeometry(x, y, 400, 300)
            self.statistic_window.raise_()

        current = getattr(self, f'btn_human_{randint(1, 4)}')
        g = current.geometry()
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        x += randint(-3, 3)
        y += randint(-3, 3)
        current.setGeometry(x, y, w, h)

        g = self.btn_info.geometry()
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        x += randint(-3, 3)
        y += randint(-3, 3)
        self.btn_info.setGeometry(x, y, w, h)

        g = self.deep_5.geometry()
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        y -= 1
        self.deep_5.setGeometry(x, y, w, h)

        self.current_tasks_label.setText(f'Оно приближается к Вам.\n{(y - 119) * 110 // 17}')
        QTimer.singleShot(speed, lambda: self.deep_5_up_K(end - 1, speed))

    def event_stage_38K(self):
        self.flag_hidden[1] = True
        if all(self.flag_hidden):
            self.deep_5_up_K(166, 36)
            self.flag_hidden = [False, False]

    def event_stage_39K(self):
        if not self._active:
            return
        self.statistic_window.hide()
        self.ending_window.show()
        self.hide()
        QTimer.singleShot(7000, self.ending_sound.play)
        QTimer.singleShot(15000, self.event_stage_39K_1)

    def event_stage_39K_1(self):
        self.ending_window.label.setPixmap(QPixmap(resource_path("ui/textures/seeho.png")))

        self.fade_effect = QGraphicsOpacityEffect(self.ending_window.label)
        self.ending_window.label.setGraphicsEffect(self.fade_effect)

        self.fade_anim = QPropertyAnimation(self.fade_effect, b"opacity")
        self.fade_anim.setDuration(15000)
        self.fade_anim.setStartValue(0.0)
        self.fade_anim.setEndValue(1.0)
        self.fade_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.fade_anim.start()

        self.ending_window.show()