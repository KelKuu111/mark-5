import sys
from PyQt6 import uic
from PyQt6.QtWidgets import QWidget, QApplication, QMessageBox
from game import GameWindow
from database import init_db, has_save, load_save, delete_all_saves
from paths import resource_path


class SettingsWindow(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi(resource_path('ui/settings.ui'), self)
        self.btn_settings_exit.clicked.connect(self.hide)
        self.slider_music.setRange(0, 100)
        self.slider_music.setValue(100)
        self.slider_sfx.setRange(0, 100)
        self.slider_sfx.setValue(100)


class MainMenu(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi(resource_path('ui/main_menu.ui'), self)

        self.game_window = None
        self.settings_window = SettingsWindow()

        self.btn_play.clicked.connect(self.start_game)
        self.btn_settings.clicked.connect(self.settings)
        self.btn_exit.clicked.connect(self.exit)
        self.settings_window.slider_music.valueChanged.connect(self.on_volume_changed)
        self.settings_window.slider_sfx.valueChanged.connect(self.on_volume_changed)

    def ask_save_choice(self):
        box = QMessageBox(self)
        box.setWindowTitle("Сохранение")
        box.setText("Найдено сохранение. Что делаем?")
        btn_continue = box.addButton("Продолжить", QMessageBox.ButtonRole.AcceptRole)
        btn_new = box.addButton("Новая игра", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is btn_continue:
            return True
        if box.clickedButton() is btn_new:
            return False
        return None

    def start_game(self):
        player_name = self.settings_window.edit_name.text()

        if not player_name:
            QMessageBox.warning(
                self,
                "Имя не введено",
                "Пожалуйста, введите имя персонажа в настройках, "
                "прежде чем начинать игру."
            )
            self.settings()
            self.settings_window.edit_name.setFocus()
            return

        save_data = None
        if has_save():
            choice = self.ask_save_choice()
            if choice is None:
                return
            if choice is True:
                save_data = load_save()
                if save_data is not None:
                    player_name = save_data["player_name"]
            else:
                delete_all_saves()

        if self.game_window is not None:
            self.game_window.shutdown()
            self.game_window.close()
            self.game_window = None

        self.game_window = GameWindow(self, player_name=player_name, save_data=save_data)
        self.game_window.bg_sound.play()
        self.game_window.player_name = player_name

        music = self.settings_window.slider_music.value()
        sfx = self.settings_window.slider_sfx.value()

        self.game_window.set_volume(music, sfx)
        self.game_window.show()
        self.hide()

    def settings(self):
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def on_volume_changed(self):
        if self.game_window is not None:
            music = self.settings_window.slider_music.value()
            sfx = self.settings_window.slider_sfx.value()

            self.game_window.set_volume(music, sfx)

    def exit(self):
        QApplication.quit()


if __name__ == '__main__':
    init_db()
    app = QApplication(sys.argv)
    ex = MainMenu()
    ex.show()
    sys.exit(app.exec())