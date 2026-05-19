from PyQt5 import QtCore, QtGui, QtWidgets
from qfluentwidgets import PillToolButton, PushButton

from view.ui_theme import APP_STYLE_SHEET, TOKENS


class StatusPillButton(QtWidgets.QPushButton):
    def __init__(self, pending_text, live_text, parent=None):
        super().__init__(pending_text, parent)
        self.pending_text = pending_text
        self.live_text = live_text
        self._hovered = False
        self.setCheckable(True)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedHeight(38)
        self.setFixedWidth(180)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def setChecked(self, checked):
        super().setChecked(checked)
        self.setText(self.live_text if checked else self.pending_text)
        self.update()

    def setIcon(self, icon):
        self.update()

    def nextCheckState(self):
        return

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        rect = self.rect().adjusted(1, 1, -1, -1)
        radius = rect.height() / 2
        bg = QtGui.QColor(82, 91, 107)
        border = QtGui.QColor(148, 163, 184, 48)
        if self._hovered and not self.isChecked():
            bg = QtGui.QColor(74, 84, 102)
            border = QtGui.QColor(148, 163, 184, 82)
        elif self._hovered:
            border = QtGui.QColor(148, 163, 184, 82)
        if not self.isEnabled():
            bg = QtGui.QColor(15, 23, 42, 96)

        painter.setBrush(bg)
        painter.setPen(QtGui.QPen(border, 1))
        painter.drawRoundedRect(rect, radius, radius)

        dot = QtGui.QColor(TOKENS["status_live"] if self.isChecked() else TOKENS["status_pending"])
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(dot)
        painter.drawEllipse(QtCore.QPointF(18, rect.center().y()), 4.5, 4.5)

        painter.setPen(QtGui.QColor("#E2E8F0" if self.isEnabled() else "#7C8EA6"))
        font = painter.font()
        font.setPixelSize(13)
        font.setWeight(QtGui.QFont.Bold)
        painter.setFont(font)
        text_rect = rect.adjusted(32, 0, 12, 0)
        painter.drawText(text_rect, QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft, self.text())


class CopyIconButton(QtWidgets.QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hovered = False
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedSize(22, 22)
        self.setToolTip("Copy matrix as Python np.array")
        self.setFlat(True)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)

        if self.isEnabled():
            bg = QtGui.QColor("#FFFFFF" if self._hovered else "#F8FAFC")
            border = QtGui.QColor("#94A3B8" if self._hovered else "#CBD5E1")
            icon = QtGui.QColor("#64748B")
        else:
            bg = QtGui.QColor("#FBFCFE")
            border = QtGui.QColor("#E2E8F0")
            icon = QtGui.QColor("#CBD5E1")

        painter.setBrush(bg)
        painter.setPen(QtGui.QPen(border, 1))
        painter.drawRoundedRect(rect, 6, 6)

        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(icon, 1.35))
        painter.drawRoundedRect(QtCore.QRectF(8, 6, 7, 9), 1.5, 1.5)
        painter.drawRoundedRect(QtCore.QRectF(6, 8, 7, 9), 1.5, 1.5)


class CleanSelectButton(QtWidgets.QWidget):
    currentIndexChanged = QtCore.pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self._current_index = -1
        self._hovered = False
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAutoFillBackground(False)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedHeight(46)
        self.setMinimumWidth(80)

    def addItem(self, text):
        self.addItems([text])

    def addItems(self, texts):
        for text in texts:
            self._items.append(str(text))
        if self._current_index < 0 and self._items:
            self._set_current_index(0, emit=False)

    def clear(self):
        self._items = []
        self._set_current_index(-1, emit=False)

    def count(self):
        return len(self._items)

    def currentText(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index]
        return ""

    def currentIndex(self):
        return self._current_index

    def setCurrentIndex(self, index):
        self._set_current_index(index, emit=True)

    def setCurrentText(self, text):
        try:
            index = self._items.index(str(text))
        except ValueError:
            return
        self._set_current_index(index, emit=True)

    def _set_current_index(self, index, emit):
        if index < -1 or index >= len(self._items) or index == self._current_index:
            return
        self._current_index = index
        self.update()
        if emit:
            self.currentIndexChanged.emit(index)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self.isEnabled():
            self._show_menu()
            event.accept()
            return
        super().mousePressEvent(event)

    def _show_menu(self):
        if not self._items:
            return
        menu = QtWidgets.QMenu(self)
        menu.setObjectName("cleanSelectMenu")
        menu.setWindowFlags(menu.windowFlags() | QtCore.Qt.FramelessWindowHint | QtCore.Qt.NoDropShadowWindowHint)
        menu.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        menu.setFixedWidth(self.width())
        for index, text in enumerate(self._items):
            action = menu.addAction(text)
            action.setData(index)
            action.setCheckable(True)
            action.setChecked(index == self._current_index)
        action = menu.exec_(self.mapToGlobal(QtCore.QPoint(0, self.height() - 1)))
        if action is not None:
            self._set_current_index(action.data(), emit=True)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)

        if not self.isEnabled():
            background = QtGui.QColor("#FBFCFE")
            text_color = QtGui.QColor("#94A3B8")
            arrow_color = QtGui.QColor("#CBD5E1")
            border_color = QtGui.QColor("#E2E8F0")
        else:
            background = QtGui.QColor("#FFFFFF" if self._hovered else "#F8FAFC")
            text_color = QtGui.QColor("#0F172A")
            arrow_color = QtGui.QColor("#64748B")
            border_color = QtGui.QColor("#94A3B8" if self._hovered else "#CBD5E1")

        path = QtGui.QPainterPath()
        path.addRoundedRect(rect, 9, 9)
        painter.fillPath(path, background)
        painter.setPen(QtGui.QPen(border_color, 1))
        painter.drawPath(path)

        font = painter.font()
        font.setPixelSize(12)
        font.setWeight(QtGui.QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(text_color)
        painter.drawText(rect.adjusted(12, 0, -34, 0), QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft, self.currentText())

        center = QtCore.QPointF(rect.right() - 18, rect.center().y() + 1)
        arrow = QtGui.QPolygonF(
            [
                QtCore.QPointF(center.x() - 5, center.y() - 3),
                QtCore.QPointF(center.x() + 5, center.y() - 3),
                QtCore.QPointF(center.x(), center.y() + 4),
            ]
        )
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(arrow_color)
        painter.drawPolygon(arrow)


class CleanLineEdit(QtWidgets.QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hovered = False
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAutoFillBackground(False)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setFixedHeight(46)
        self.editor = QtWidgets.QLineEdit(self)
        self.editor.setObjectName("cleanFieldEditor")
        self.editor.setFrame(False)
        self.editor.setTextMargins(0, 0, 0, 0)
        self.editor.setStyleSheet(
            "QLineEdit#cleanFieldEditor { background: transparent; border: none; color: #0F172A; "
            "font-size: 12px; font-weight: 600; }"
            "QLineEdit#cleanFieldEditor:disabled { color: #94A3B8; }"
        )

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 1, 12, 1)
        layout.setSpacing(0)
        layout.addWidget(self.editor)

    def text(self):
        return self.editor.text()

    def setText(self, text):
        self.editor.setText(text)

    def setToolTip(self, text):
        super().setToolTip(text)
        self.editor.setToolTip(text)

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.editor.setEnabled(enabled)
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if not self.isEnabled():
            background = QtGui.QColor("#FBFCFE")
            border_color = QtGui.QColor("#E2E8F0")
        elif self.editor.hasFocus() or self._hovered:
            background = QtGui.QColor("#FFFFFF")
            border_color = QtGui.QColor("#19C8D2" if self.editor.hasFocus() else "#94A3B8")
        else:
            background = QtGui.QColor("#F8FAFC")
            border_color = QtGui.QColor("#CBD5E1")
        path = QtGui.QPainterPath()
        path.addRoundedRect(rect, 9, 9)
        painter.fillPath(path, background)
        painter.setPen(QtGui.QPen(border_color, 1))
        painter.drawPath(path)
        super().paintEvent(event)


class PoseValueBlock(QtWidgets.QWidget):
    def __init__(self, axis, parent=None):
        super().__init__(parent)
        self.setObjectName("poseValueBlock")
        self.setMinimumHeight(48)

        self.axis_label = QtWidgets.QLabel(axis, self)
        self.axis_label.setObjectName("poseAxis")
        self.value_label = QtWidgets.QLabel("--", self)
        self.value_label.setObjectName("poseValue")
        self.unit_label = QtWidgets.QLabel("", self)
        self.unit_label.setObjectName("poseUnit")

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(9, 7, 9, 8)
        layout.setSpacing(2)
        layout.addWidget(self.axis_label)

        value_row = QtWidgets.QHBoxLayout()
        value_row.setContentsMargins(0, 0, 0, 0)
        value_row.setSpacing(4)
        value_row.addWidget(self.value_label, 1)
        value_row.addWidget(self.unit_label, 0, QtCore.Qt.AlignBottom)
        layout.addLayout(value_row)

    def setText(self, text):
        text = str(text).strip()
        if ":" in text:
            axis, value = text.split(":", 1)
            self.axis_label.setText(axis.strip())
            value = value.strip()
        else:
            value = text

        if value == "--" or value.startswith("--"):
            parts = value.split(maxsplit=1)
            self.value_label.setText("--")
            self.unit_label.setText(parts[1] if len(parts) > 1 else "")
            return

        parts = value.rsplit(" ", 1)
        self.value_label.setText(parts[0])
        self.unit_label.setText(parts[1] if len(parts) > 1 else "")

    def text(self):
        unit = self.unit_label.text()
        suffix = f" {unit}" if unit else ""
        return f"{self.axis_label.text()}: {self.value_label.text()}{suffix}"


class Ui_HandeyeCalib(object):
    def setupUi(self, HandeyeCalib):
        HandeyeCalib.setObjectName("HandeyeCalib")
        HandeyeCalib.resize(1366, 680)
        HandeyeCalib.setMinimumSize(1360, 650)
        HandeyeCalib.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        HandeyeCalib.setStyleSheet(APP_STYLE_SHEET)

        self.pageBackdrop = QtWidgets.QFrame(HandeyeCalib)
        self.pageBackdrop.setObjectName("pageBackdrop")

        self.rootLayout = QtWidgets.QVBoxLayout(self.pageBackdrop)
        self.rootLayout.setContentsMargins(18, 18, 18, 18)
        self.rootLayout.setSpacing(14)

        self._build_header()
        self._build_body()

        outer_layout = QtWidgets.QVBoxLayout(HandeyeCalib)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(self.pageBackdrop)

        QtCore.QMetaObject.connectSlotsByName(HandeyeCalib)

    def _build_header(self):
        self.headerFrame = QtWidgets.QFrame(self.pageBackdrop)
        self.headerFrame.setObjectName("headerFrame")
        self.headerFrame.setFixedHeight(64)
        self.rootLayout.addWidget(self.headerFrame)

        layout = QtWidgets.QHBoxLayout(self.headerFrame)
        layout.setContentsMargins(22, 10, 18, 10)
        layout.setSpacing(12)

        self.titleLabel = QtWidgets.QLabel(self.headerFrame)
        self.titleLabel.setObjectName("appTitle")
        self.titleLabel.setText("Hand-Eye Calibration")
        layout.addWidget(self.titleLabel)
        layout.addStretch(1)

        self.connect_camera = StatusPillButton("Camera Pending", "Camera Live", self.headerFrame)
        self.connect_camera.setObjectName("connect_camera")
        self.connect_robot = StatusPillButton("Robot Pending", "Robot Live", self.headerFrame)
        self.connect_robot.setObjectName("connect_robot")
        layout.addWidget(self.connect_camera)
        layout.addWidget(self.connect_robot)

        self.minimize = PillToolButton(self.headerFrame)
        self.minimize.setObjectName("minimize")
        self.minimize.setFixedSize(30, 30)
        self.exit = PillToolButton(self.headerFrame)
        self.exit.setObjectName("exit")
        self.exit.setFixedSize(30, 30)
        layout.addWidget(self.minimize)
        layout.addWidget(self.exit)

    def _build_body(self):
        self.bodyLayout = QtWidgets.QHBoxLayout()
        self.bodyLayout.setContentsMargins(0, 0, 0, 0)
        self.bodyLayout.setSpacing(14)
        self.rootLayout.addLayout(self.bodyLayout, 1)

        self._build_left_sidebar()
        self._build_camera_panel()
        self._build_setup_panel()

    def _build_left_sidebar(self):
        self.leftSidebar = QtWidgets.QFrame(self.pageBackdrop)
        self.leftSidebar.setObjectName("leftSidebar")
        self.leftSidebar.setFixedWidth(280)
        self.leftSidebar.setFixedHeight(548)
        self.bodyLayout.addWidget(self.leftSidebar, 0, QtCore.Qt.AlignTop)

        layout = QtWidgets.QVBoxLayout(self.leftSidebar)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        self.targetPosePanel = self._pose_card("Target Pose", "target")
        self.robotPosePanel = self._pose_card("Robot Pose", "robot")
        layout.addWidget(self.targetPosePanel)
        layout.addWidget(self.robotPosePanel)
        self.calibrationMessagePanel = self._info_panel(
            "Calibration Status",
            "",
            "calibrationMessageContent",
        )
        layout.addWidget(self.calibrationMessagePanel)

    def _build_camera_panel(self):
        self.frame = QtWidgets.QFrame(self.pageBackdrop)
        self.frame.setObjectName("cameraPanel")
        self.frame.setFixedWidth(672)
        self.frame.setFixedHeight(548)
        self.frame.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Maximum)
        self.bodyLayout.addWidget(self.frame, 0, QtCore.Qt.AlignTop)

        layout = QtWidgets.QVBoxLayout(self.frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.cameraTitle = QtWidgets.QLabel(self.frame)
        self.cameraTitle.setObjectName("cameraTitle")
        self.cameraTitle.setText("Camera")
        layout.addWidget(self.cameraTitle)

        self.PixmapLabel = QtWidgets.QLabel(self.frame)
        self.PixmapLabel.setObjectName("PixmapLabel")
        self.PixmapLabel.setFixedSize(640, 480)
        self.PixmapLabel.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.PixmapLabel, 0, QtCore.Qt.AlignCenter)

    def _build_setup_panel(self):
        self.rightSidebar = QtWidgets.QFrame(self.pageBackdrop)
        self.rightSidebar.setObjectName("rightSidebar")
        self.rightSidebar.setFixedWidth(320)
        self.rightSidebar.setFixedHeight(548)
        self.bodyLayout.addWidget(self.rightSidebar, 0, QtCore.Qt.AlignTop)

        right_layout = QtWidgets.QVBoxLayout(self.rightSidebar)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        self.setupPanel = QtWidgets.QFrame(self.pageBackdrop)
        self.setupPanel.setObjectName("setupPanel")
        self.setupPanel.setFixedWidth(320)
        self.setupPanel.setFixedHeight(292)
        self.setupPanel.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Maximum)
        right_layout.addWidget(self.setupPanel)

        layout = QtWidgets.QVBoxLayout(self.setupPanel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(4)

        self.settingsTitle = QtWidgets.QLabel(self.setupPanel)
        self.settingsTitle.setObjectName("setupTitle")
        self.settingsTitle.setText("Calibration Setup")
        self.settingsTitle.setFixedHeight(22)
        layout.addWidget(self.settingsTitle)

        self.mount_type = CleanSelectButton(self.setupPanel)
        self.mount_type.setObjectName("mount_type")
        self.target_type = CleanSelectButton(self.setupPanel)
        self.target_type.setObjectName("target_type")
        self.robot_ip = CleanLineEdit(self.setupPanel)
        self.robot_ip.setObjectName("robot_ip")
        self.calibration_algorithm = CleanSelectButton(self.setupPanel)
        self.calibration_algorithm.setObjectName("calibration_algorithm")
        self.robot_type = CleanSelectButton(self.setupPanel)
        self.robot_type.setObjectName("robot_type")
        self.camera_id = CleanSelectButton(self.setupPanel)
        self.camera_id.setObjectName("camera_id")
        for field in (
            self.mount_type,
            self.target_type,
            self.robot_ip,
            self.calibration_algorithm,
            self.robot_type,
            self.camera_id,
        ):
            field.setFixedHeight(32)

        self.formGrid = QtWidgets.QGridLayout()
        self.formGrid.setHorizontalSpacing(10)
        self.formGrid.setVerticalSpacing(3)
        layout.addLayout(self.formGrid)
        self._add_field(0, 0, "Mount", self.mount_type)
        self._add_field(0, 1, "Target", self.target_type)
        self._add_field(1, 0, "Robot IP", self.robot_ip, 1, 2)
        self._add_field(2, 0, "Algorithm", self.calibration_algorithm)
        self._add_field(2, 1, "Robot Type", self.robot_type)
        self._add_field(3, 0, "Camera ID", self.camera_id, 1, 2)

        layout.addSpacing(2)

        self.actionLayout = QtWidgets.QHBoxLayout()
        self.actionLayout.setContentsMargins(0, 0, 0, 0)
        self.actionLayout.setSpacing(10)
        self.settings = PushButton(self.setupPanel)
        self.settings.setObjectName("settings")
        self.settings.setText("Settings")
        self.settings.setFixedHeight(32)
        self.start = PushButton(self.setupPanel)
        self.start.setObjectName("start")
        self.start.setText("Start")
        self.start.setFixedHeight(32)
        self.actionLayout.addWidget(self.settings)
        self.actionLayout.addWidget(self.start)
        layout.addLayout(self.actionLayout)

        self.resultPanel = QtWidgets.QFrame(self.rightSidebar)
        self.resultPanel.setObjectName("resultPanel")
        self.resultPanel.setFixedWidth(320)
        self.resultPanel.setFixedHeight(246)
        result_layout = QtWidgets.QVBoxLayout(self.resultPanel)
        result_layout.setContentsMargins(16, 10, 16, 10)
        result_layout.setSpacing(6)

        self.resultTitle = QtWidgets.QLabel(self.resultPanel)
        self.resultTitle.setObjectName("panelTitle")
        self.resultTitle.setText("Calibration Result")
        result_layout.addWidget(self.resultTitle, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)

        result_sections = QtWidgets.QVBoxLayout()
        result_sections.setContentsMargins(0, 0, 0, 0)
        result_sections.setSpacing(8)

        matrix_card = QtWidgets.QFrame(self.resultPanel)
        matrix_card.setObjectName("resultMetricCard")
        matrix_card.setFixedHeight(102)
        matrix_column = QtWidgets.QVBoxLayout(matrix_card)
        matrix_column.setContentsMargins(10, 7, 10, 7)
        matrix_column.setSpacing(2)
        matrix_title = QtWidgets.QLabel(self.resultPanel)
        matrix_title.setObjectName("resultColumnTitle")
        matrix_title.setText("Matrix")
        matrix_header = QtWidgets.QHBoxLayout()
        matrix_header.setContentsMargins(0, 0, 0, 0)
        matrix_header.setSpacing(4)
        matrix_header.addWidget(matrix_title, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        matrix_header.addStretch(1)
        self.copyMatrix = CopyIconButton(self.resultPanel)
        self.copyMatrix.setObjectName("copyMatrix")
        self.copyMatrix.setEnabled(False)
        matrix_header.addWidget(self.copyMatrix, 0, QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.resultMatrix = QtWidgets.QLabel(self.resultPanel)
        self.resultMatrix.setObjectName("resultMatrix")
        self.resultMatrix.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.resultMatrix.setText("--")
        self.resultMatrix.setWordWrap(False)
        matrix_column.addLayout(matrix_header)
        matrix_column.addWidget(self.resultMatrix, 1, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)

        validation_card = QtWidgets.QFrame(self.resultPanel)
        validation_card.setObjectName("resultMetricCard")
        validation_card.setFixedHeight(74)
        validation_column = QtWidgets.QVBoxLayout(validation_card)
        validation_column.setContentsMargins(10, 7, 10, 7)
        validation_column.setSpacing(2)
        validation_title = QtWidgets.QLabel(self.resultPanel)
        validation_title.setObjectName("resultColumnTitle")
        validation_title.setText("Validation")
        self.resultQuality = QtWidgets.QLabel(self.resultPanel)
        self.resultQuality.setObjectName("resultQuality")
        self.resultQuality.setProperty("empty", True)
        self.resultQuality.setFixedWidth(48)
        self.resultQuality.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.resultQuality.setText("--")
        self.resultSummary = QtWidgets.QLabel(self.resultPanel)
        self.resultSummary.setObjectName("resultSummary")
        self.resultSummary.setTextFormat(QtCore.Qt.RichText)
        self.resultSummary.setWordWrap(False)
        self.resultSummary.setText("")
        validation_column.addWidget(validation_title, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        validation_body = QtWidgets.QHBoxLayout()
        validation_body.setContentsMargins(0, 0, 0, 0)
        validation_body.setSpacing(12)
        validation_body.addWidget(self.resultQuality, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        validation_body.addWidget(self.resultSummary, 1, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        validation_column.addLayout(validation_body, 1)

        result_sections.addWidget(matrix_card)
        result_sections.addWidget(validation_card)
        result_layout.addLayout(result_sections, 1)
        right_layout.addWidget(self.resultPanel)

    def _pose_card(self, title, prefix):
        card = QtWidgets.QFrame(self.leftSidebar)
        card.setObjectName("poseCard")
        layout = QtWidgets.QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        heading = QtWidgets.QLabel(card)
        heading.setObjectName("poseTitle")
        heading.setText(title)
        layout.addWidget(heading)

        grid = QtWidgets.QHBoxLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        layout.addLayout(grid)

        translation_column = QtWidgets.QVBoxLayout()
        translation_column.setSpacing(8)
        rotation_column = QtWidgets.QVBoxLayout()
        rotation_column.setSpacing(8)
        grid.addLayout(translation_column)
        grid.addLayout(rotation_column)

        for axis in ("X", "Y", "Z"):
            block = PoseValueBlock(axis, card)
            translation_column.addWidget(block)
            setattr(self, f"{prefix}_{axis.lower()}", block)

        for axis, attr in (("Rx", "rx"), ("Ry", "ry"), ("Rz", "rz")):
            block = PoseValueBlock(axis, card)
            rotation_column.addWidget(block)
            setattr(self, f"{prefix}_{attr}", block)

        return card

    def _info_panel(self, title, content, content_name):
        panel = QtWidgets.QFrame(self.leftSidebar)
        panel.setObjectName("infoPanel")
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        heading = QtWidgets.QLabel(panel)
        heading.setObjectName("panelTitle")
        heading.setText(title)
        layout.addWidget(heading)

        if content_name == "calibrationMessageContent":
            status = QtWidgets.QLabel(panel)
            status.setObjectName("calibrationStatusContent")
            status.setText("Waiting")
            layout.addWidget(status)
            setattr(self, "calibrationStatusContent", status)

        label = QtWidgets.QLabel(panel)
        label.setObjectName(content_name)
        label.setWordWrap(True)
        label.setText(content)
        layout.addWidget(label)
        setattr(self, content_name, label)
        return panel

    def _add_field(self, row, column, label_text, field, row_span=1, column_span=1):
        wrapper = QtWidgets.QWidget(self.setupPanel)
        wrapper.setFixedHeight(48)
        layout = QtWidgets.QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)

        label = QtWidgets.QLabel(label_text, wrapper)
        label.setObjectName("setupFieldLabel")
        label.setFixedHeight(15)
        layout.addWidget(label)
        layout.addWidget(field)
        self.formGrid.addWidget(wrapper, row, column, row_span, column_span)
