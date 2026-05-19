#!/usr/bin/env python
# coding: utf-8

import threading
import time
import textwrap
import json
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QObject, QRunnable, Qt, QThread, QThreadPool, QTimer, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import FluentIcon as FIF
from qfluentwidgets import Flyout, FlyoutAnimationType, InfoBarIcon

from handeye.handeye_calib import HandeyeCalibration
from handeye.handeye_robot import IK_Solver, generate_poses_around_state, is_pose_repeated, validate_pose
from rs_camera.rs_application import RSApplication
from universal_robot.ur_api import URDashboard, URRTInterface
from util.coordinate_trans import rm2rpy, rv2rpy
from view.handeye_calib_ui import Ui_HandeyeCalib
from view.ui_theme import START_RUNNING_STYLE


def is_valid_target_pose(matrix):
    return (
        isinstance(matrix, np.ndarray)
        and matrix.shape == (4, 4)
        and np.isclose(matrix[3, 3], 1.0)
        and np.all(np.isfinite(matrix))
        and not np.allclose(matrix[:3, :3], 0)
    )


class CalibrationSignals(QObject):
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(str, np.ndarray, dict)
    canceled = pyqtSignal(str)
    error = pyqtSignal(str)


class CalibrationWorker(QRunnable):
    def __init__(
        self,
        ur_cmd,
        robot_type,
        mount_type,
        translation_delta,
        angle_delta,
        camera_id,
        target_pose_getter,
    ):
        super().__init__()
        self.ur_cmd = ur_cmd
        self.robot_type = robot_type
        self.mount_type = mount_type
        self.translation_delta = translation_delta
        self.angle_delta = angle_delta
        self.camera_id = camera_id or "camera"
        self.target_pose_getter = target_pose_getter
        self.stop_event = threading.Event()
        self.signals = CalibrationSignals()
        self.setAutoDelete(False)

    def cancel(self):
        self.stop_event.set()

    def _check_cancelled(self):
        if self.stop_event.is_set():
            raise InterruptedError("Calibration canceled")

    def _wait_for_valid_target_pose(self, min_seq, timeout=1.2, valid_frames=1):
        deadline = time.monotonic() + timeout
        latest_pose = None
        valid_count = 0
        last_counted_seq = -1

        while time.monotonic() < deadline:
            self._check_cancelled()
            target_pose, seq, _updated_at = self.target_pose_getter()
            if seq > min_seq and seq != last_counted_seq and is_valid_target_pose(target_pose):
                latest_pose = target_pose
                valid_count += 1
                last_counted_seq = seq
                if valid_count >= valid_frames:
                    return latest_pose
            elif seq != last_counted_seq:
                valid_count = 0
            time.sleep(0.05)

        return None

    @pyqtSlot()
    def run(self):
        hand = []
        eye = []
        executed_pose_list = []
        consecutive_target_misses = 0

        try:
            IK_Solver.set_dh_param(self.robot_type)
            start_pose = HandEyeCalib._convert_robot_pose(self.ur_cmd.get_tcp_pose())
            target_poses = generate_poses_around_state(start_pose, self.translation_delta, self.angle_delta)
            total_poses = len(target_poses)

            for pose_index, target_pose in enumerate(target_poses, start=1):
                self._check_cancelled()

                self.signals.progress.emit(pose_index, total_poses, "Pose")
                current_joints = self.ur_cmd.get_joint_positions()
                try:
                    validated_pose = validate_pose(target_pose, current_joints)
                except Exception:
                    self.signals.progress.emit(pose_index, total_poses, "Pose skipped: no IK solution")
                    continue

                if is_pose_repeated(validated_pose, executed_pose_list):
                    self.signals.progress.emit(pose_index, total_poses, "Pose skipped: repeated IK")
                    continue

                executed_pose_list.append(validated_pose)
                self.ur_cmd.movej(validated_pose, 0.4, 0.1)
                self.ur_cmd.wait_arrive_joint(validated_pose, timeout=30.0, stop_event=self.stop_event)
                time.sleep(0.5)

                _pose, arrival_seq, _updated_at = self.target_pose_getter()
                target_matrix = self._wait_for_valid_target_pose(arrival_seq)
                if target_matrix is None:
                    self.signals.progress.emit(
                        pose_index,
                        total_poses,
                        "Target not detected, skipping pose",
                    )
                    consecutive_target_misses += 1
                    if consecutive_target_misses >= 3:
                        raise RuntimeError("Target not detected for 3 consecutive poses")
                    continue

                consecutive_target_misses = 0
                hand.append(HandEyeCalib._convert_robot_pose(self.ur_cmd.get_tcp_pose()))
                eye.append(HandEyeCalib._convert_camera_pose(target_matrix))
                self.signals.progress.emit(pose_index, total_poses, f"Collected {len(hand)} valid samples")

            if len(hand) < 3:
                raise RuntimeError(f"Only collected {len(hand)} valid samples; at least 3 are required")

            hand_eye_calib = HandeyeCalibration(hand, eye, method=self.mount_type)
            result = hand_eye_calib.calibrate()
            validation_report = hand_eye_calib.validate_result(result)
            file_name = f"calibration_result_{self.camera_id}.csv"
            report_name = f"calibration_validation_{self.camera_id}.json"
            np.savetxt(file_name, result, delimiter=",")
            with open(report_name, "w", encoding="utf-8") as report_file:
                json.dump(validation_report, report_file, indent=2)
            self.signals.finished.emit(file_name, result, validation_report)
        except InterruptedError as e:
            try:
                self.ur_cmd.stop_motion()
            except Exception:
                pass
            self.signals.canceled.emit(str(e))
        except Exception as e:
            self.signals.error.emit(str(e))


class SettingsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Detailed Settings")
        self.setModal(True)
        self.setMinimumWidth(360)

        self.chess_x = self._spin_box(2, 30, parent.chessboard_x_number)
        self.chess_y = self._spin_box(2, 30, parent.chessboard_y_number)
        self.chess_cell_size_mm = self._double_spin_box(0.01, 1000.0, parent.chessboard_cell_size, 2, 1.0)
        self.translation_delta_m = self._double_spin_box(0.001, 1.0, parent.translation_delta, 3, 0.001)
        self.angle_delta_deg = self._double_spin_box(0.01, 180.0, parent.angle_delta, 2, 1.0)
        self.aruco_tag_size_mm = self._double_spin_box(0.01, 1000.0, parent.aruco_tag_size * 1000, 2, 1.0)
        self.robot_ip = QLineEdit(parent.robot_ip.text())
        self.robot_ip.setEnabled(not parent.ur_cmd)
        if parent.ur_cmd:
            self.robot_ip.setToolTip("Disconnect the robot before changing Robot IP.")

        form = QFormLayout()
        form.addRow("Chessboard corners X", self.chess_x)
        form.addRow("Chessboard corners Y", self.chess_y)
        form.addRow("Chessboard cell size", self._with_unit(self.chess_cell_size_mm, "mm"))
        form.addRow("Motion translation delta", self._with_unit(self.translation_delta_m, "m"))
        form.addRow("Motion angle delta", self._with_unit(self.angle_delta_deg, "deg"))
        form.addRow("Aruco tag size", self._with_unit(self.aruco_tag_size_mm, "mm"))
        form.addRow("Robot IP", self.robot_ip)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    @staticmethod
    def _spin_box(minimum, maximum, value):
        field = QSpinBox()
        field.setRange(minimum, maximum)
        field.setValue(value)
        return field

    @staticmethod
    def _double_spin_box(minimum, maximum, value, decimals, step):
        field = QDoubleSpinBox()
        field.setRange(minimum, maximum)
        field.setDecimals(decimals)
        field.setSingleStep(step)
        field.setValue(value)
        return field

    @staticmethod
    def _with_unit(field, unit):
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(field)
        label = QLabel(unit)
        label.setMinimumWidth(32)
        layout.addWidget(label)
        wrapper = QWidget()
        wrapper.setLayout(layout)
        return wrapper

    def values(self):
        return {
            "Chessboard_x_number": self.chess_x.value(),
            "Chessboard_y_number": self.chess_y.value(),
            "Chessboard_cell_size": self.chess_cell_size_mm.value(),
            "Translation_delta": self.translation_delta_m.value(),
            "Angle_delta": self.angle_delta_deg.value(),
            "Aruco_tag_size": self.aruco_tag_size_mm.value() / 1000,
            "Robot_IP": self.robot_ip.text().strip(),
        }


class HandEyeCalib(Ui_HandeyeCalib, QWidget):
    def __init__(self, env):
        super().__init__()
        self.setupUi(self)

        self.thread_pool = QThreadPool.globalInstance()
        self.ur_dash = None
        self.ur_cmd = None
        self.camera = None
        self.calibration_worker = None

        self.robot_timer = QTimer()
        self.robot_timer.setInterval(250)
        self.camera_on = False
        self.camera_starting = False
        self.calibrating = False
        self.stopping_calibration = False
        self._closing = False
        self._drag_pos = None

        self.M_target_to_camera = np.zeros((4, 4))
        self._target_pose_seq = 0
        self._target_pose_updated_at = 0.0
        self._target_pose_lock = threading.Lock()

        self.translation_delta = float(env["Translation_delta"])
        self.angle_delta = float(env["Angle_delta"])
        self.chessboard_x_number = int(env["Chessboard_x_number"])
        self.chessboard_y_number = int(env["Chessboard_y_number"])
        self.chessboard_cell_size = float(env["Chessboard_cell_size"])
        self.aruco_tag_size = float(env["Aruco_tag_size"])
        self.robot_ip.setText(str(env["Robot_IP"]))

        self.latest_result_matrix = None

        self._init_window()
        self._bind_slots()
        self._reset_robot_pose_labels()
        self._reset_target_pose()

    def handle_start_button(self):
        if self.calibrating:
            self.stop_calibration()
        else:
            self.start_calibration()

    def start_calibration(self):
        if not self.ur_cmd or not self.ur_dash:
            self._set_calibration_message("Waiting", "Robot is not connected.")
            self._show_flyout(InfoBarIcon.ERROR, "Run Error", "Robot is not connected !", self.start)
        elif not self.camera_on:
            self._set_calibration_message("Waiting", "Camera is not connected.")
            self._show_flyout(InfoBarIcon.ERROR, "Run Error", "Camera is not connected !", self.start)
        elif not self._has_fresh_target_pose():
            self._set_calibration_message("Waiting", "Target is not detected.")
            self._show_flyout(InfoBarIcon.ERROR, "Run Error", "Target is not detected !", self.start)
        else:
            self.calibrating = True
            self.stopping_calibration = False
            self._set_calibration_controls_enabled(False)
            self._set_start_button_running(True)
            if self.ur_cmd and not self.robot_timer.isActive():
                self.robot_timer.start()
            self._set_calibration_message("In progress", "Waiting for pose samples...")
            self._clear_result_panel()

            worker = CalibrationWorker(
                self.ur_cmd,
                self.robot_type.currentText(),
                self.mount_type.currentText(),
                self.translation_delta,
                self.angle_delta,
                self.camera_id.currentText(),
                self._get_latest_target_pose,
            )
            worker.signals.progress.connect(self._on_calibration_progress)
            worker.signals.finished.connect(self._on_calibration_finished)
            worker.signals.canceled.connect(self._on_calibration_canceled)
            worker.signals.error.connect(self._on_calibration_error)
            self.calibration_worker = worker
            self.thread_pool.start(worker)

    def stop_calibration(self):
        if not self.calibrating or self.stopping_calibration:
            return

        self.stopping_calibration = True
        self.start.setEnabled(False)
        self.start.setText("Stopping")
        self._set_calibration_message("Stop", "Stopping robot motion...")
        self._clear_result_panel()
        if self.calibration_worker:
            self.calibration_worker.cancel()
        self._stop_robot_motion(show_error=True)

    def _get_latest_target_pose(self):
        with self._target_pose_lock:
            return self.M_target_to_camera.copy(), self._target_pose_seq, self._target_pose_updated_at

    def _has_fresh_target_pose(self, max_age=1.0):
        target_pose, _seq, updated_at = self._get_latest_target_pose()
        return is_valid_target_pose(target_pose) and time.monotonic() - updated_at <= max_age

    def _finish_calibration_ui(self, restart_robot_timer=True):
        self.calibrating = False
        self.stopping_calibration = False
        self.calibration_worker = None
        self._set_start_button_running(False)
        self._set_calibration_controls_enabled(True)
        self.start.setEnabled(True)
        if restart_robot_timer and self.ur_cmd:
            self.robot_timer.start()

    def _on_calibration_progress(self, current, total, message):
        progress = self._format_progress_message(current, total, message)
        self._set_calibration_message("In progress", progress)

    def _on_calibration_finished(self, file_name, result, validation_report):
        report_name = file_name.replace("calibration_result_", "calibration_validation_").replace(".csv", ".json")
        self._set_calibration_message("Finished", f"Result: {file_name}\nValidation: {report_name}")
        self._finish_calibration_ui()
        if not self._closing:
            self._show_validation_result(file_name, result, validation_report)

    def _on_calibration_canceled(self, message):
        self._set_calibration_message("Stop", message or "Calibration stopped.")
        self._clear_result_panel()
        self._finish_calibration_ui(restart_robot_timer=not self._closing)

    def _on_calibration_error(self, message):
        self._set_calibration_message("Stop", f"Calibration failed: {message}")
        self._clear_result_panel()
        lower_message = message.lower()
        script_stopped = "control script is not running" in lower_message
        connection_lost = (
            any(token in lower_message for token in ("socket", "timed out", "connection", "rtde"))
            and not script_stopped
        )
        self._finish_calibration_ui(restart_robot_timer=not connection_lost)
        if connection_lost:
            self._disconnect_robot()
        if not self._closing:
            self._show_flyout(InfoBarIcon.ERROR, "Calibration Error", message, self.start)

    @staticmethod
    def _convert_robot_pose(pose):
        pose = list(pose)
        pose[0:3] = [i / 1000 for i in pose[0:3]]
        pose[3:6] = rv2rpy(pose[3], pose[4], pose[5])
        return pose

    @staticmethod
    def _convert_camera_pose(matrix):
        eye_translation = [matrix[i, 3] / 1000 for i in range(3)]
        eye_rotation = [rm2rpy(matrix[:3, :3])[i] for i in range(3)]
        return eye_translation + eye_rotation

    def handle_robot_connection(self):
        if self.calibrating:
            self._show_flyout(
                InfoBarIcon.ERROR,
                "Run Error",
                "Stop calibration before changing robot connection !",
                self.connect_robot,
            )
            return

        if self.ur_dash and self.ur_cmd:
            self._disconnect_robot()
        else:
            try:
                self.ur_dash = URDashboard(ip=self.robot_ip.text(), port=29999)
                self.ur_cmd = URRTInterface(ip=self.robot_ip.text())
                self._set_robot_settings_enabled(False)
                self._set_toggle_checked(self.connect_robot, True)
                if not self.robot_timer.isActive():
                    self.robot_timer.start()
                self._show_flyout(InfoBarIcon.SUCCESS, "Success", "Robot connected successfully !", self.connect_robot)
            except Exception as e:
                self._set_toggle_checked(self.connect_robot, False)
                self._set_robot_settings_enabled(True)
                self._show_flyout(InfoBarIcon.ERROR, "Connection Error", str(e), self.connect_robot)

    def _update_robot_status(self):
        if not self.ur_cmd:
            return
        try:
            tcp_pose = self.ur_cmd.get_tcp_pose()
            self.robot_x.setText(f"X: {tcp_pose[0]:.2f} mm")
            self.robot_y.setText(f"Y: {tcp_pose[1]:.2f} mm")
            self.robot_z.setText(f"Z: {tcp_pose[2]:.2f} mm")
            self.robot_rx.setText(f"RX: {tcp_pose[3]:.3f} rad")
            self.robot_ry.setText(f"RY: {tcp_pose[4]:.3f} rad")
            self.robot_rz.setText(f"RZ: {tcp_pose[5]:.3f} rad")
        except Exception as e:
            self.robot_timer.stop()
            self._disconnect_robot()
            self._set_toggle_checked(self.connect_robot, False)
            self._show_flyout(InfoBarIcon.ERROR, "Robot Error", str(e), self.connect_robot)

    def handle_camera_connection(self):
        if self.calibrating:
            self._show_flyout(
                InfoBarIcon.ERROR,
                "Run Error",
                "Stop calibration before changing camera connection !",
                self.connect_camera,
            )
            return

        if not self.camera_on:
            if self.camera_starting:
                self._show_flyout(InfoBarIcon.ERROR, "Connection Error", "Camera is still starting !", self.connect_camera)
                return
            self._start_camera()
        else:
            self._stop_camera()

    def _start_camera(self, show_started_message=True):
        try:
            self._reset_target_pose()
            self.camera = CameraThread(
                self.chessboard_x_number,
                self.chessboard_y_number,
                self.chessboard_cell_size,
                self.aruco_tag_size,
                self.camera_id.currentText(),
            )
            self.camera.camera_started.connect(lambda: self._on_camera_started(show_started_message))
            self.camera.camera_image.connect(self._update_camera_image)
            self.camera.M_target_to_camera.connect(self._update_target_pose)
            self.camera.error.connect(self._on_camera_error)
            self.camera.set_calibration_method(self.target_type.currentText())
            self.camera_starting = True
            self.camera.start()
        except Exception as e:
            self.camera_starting = False
            self.camera_on = False
            self._set_toggle_checked(self.connect_camera, False)
            self._show_flyout(InfoBarIcon.ERROR, "Connection Error", str(e), self.connect_camera)

    def _update_camera_image(self, img):
        resized_img = cv2.resize(img, (640, 480))
        image = QImage(resized_img.data, 640, 480, resized_img.strides[0], QImage.Format_BGR888).copy()
        self.PixmapLabel.setPixmap(QPixmap.fromImage(image))

    def _update_target_pose(self, m_target_to_camera):
        with self._target_pose_lock:
            self.M_target_to_camera = m_target_to_camera.copy()
            self._target_pose_seq += 1
            self._target_pose_updated_at = time.monotonic()

        self.target_x.setText(f"X: {m_target_to_camera[0, 3]:.3f} mm")
        self.target_y.setText(f"Y: {m_target_to_camera[1, 3]:.3f} mm")
        self.target_z.setText(f"Z: {m_target_to_camera[2, 3]:.3f} mm")
        rpy = rm2rpy(m_target_to_camera[:3, :3]) if is_valid_target_pose(m_target_to_camera) else np.zeros(3)
        self.target_rx.setText(f"Rx: {rpy[0]:.3f} rad")
        self.target_ry.setText(f"Ry: {rpy[1]:.3f} rad")
        self.target_rz.setText(f"Rz: {rpy[2]:.3f} rad")

    def _update_target_type(self):
        self._reset_target_pose()
        if self.camera:
            self.camera.set_calibration_method(self.target_type.currentText())

    def _update_camera_id(self):
        if self.calibrating:
            self._show_flyout(
                InfoBarIcon.ERROR,
                "Run Error",
                "Stop calibration before changing camera !",
                self.camera_id,
            )
            return
        if not self.camera_on:
            return
        if self.camera_starting:
            self._show_flyout(InfoBarIcon.ERROR, "Connection Error", "Camera is still starting !", self.connect_camera)
            return

        self._stop_camera(keep_toggle=True)
        self._start_camera(show_started_message=False)

    def _reset_target_pose(self):
        with self._target_pose_lock:
            self.M_target_to_camera = np.zeros((4, 4))
            self.M_target_to_camera[3, 3] = 1
            self._target_pose_seq += 1
            self._target_pose_updated_at = time.monotonic()

        self.target_x.setText("X: -- mm")
        self.target_y.setText("Y: -- mm")
        self.target_z.setText("Z: -- mm")
        self.target_rx.setText("Rx: -- rad")
        self.target_ry.setText("Ry: -- rad")
        self.target_rz.setText("Rz: -- rad")

    def _reset_robot_pose_labels(self):
        self.robot_x.setText("X: -- mm")
        self.robot_y.setText("Y: -- mm")
        self.robot_z.setText("Z: -- mm")
        self.robot_rx.setText("Rx: -- rad")
        self.robot_ry.setText("Ry: -- rad")
        self.robot_rz.setText("Rz: -- rad")

    def _open_settings_dialog(self):
        if self.calibrating:
            self._show_flyout(
                InfoBarIcon.ERROR,
                "Run Error",
                "Stop calibration before changing settings !",
                self.settings,
            )
            return

        dialog = SettingsDialog(self)
        if dialog.exec_() != QDialog.Accepted:
            return

        values = dialog.values()
        self._apply_settings(values)
        self._write_env_values(values)
        if not self._closing:
            self._show_flyout(InfoBarIcon.SUCCESS, "Success", "Settings updated successfully !", self.settings)

    def _apply_settings(self, values):
        self.chessboard_x_number = int(values["Chessboard_x_number"])
        self.chessboard_y_number = int(values["Chessboard_y_number"])
        self.chessboard_cell_size = float(values["Chessboard_cell_size"])
        self.translation_delta = float(values["Translation_delta"])
        self.angle_delta = float(values["Angle_delta"])
        self.aruco_tag_size = float(values["Aruco_tag_size"])
        if not self.ur_cmd:
            self.robot_ip.setText(values["Robot_IP"])

        if self.camera_on:
            self._stop_camera(keep_toggle=True)
            self._start_camera(show_started_message=False)

    @staticmethod
    def _write_env_values(values):
        env_path = Path(__file__).resolve().parents[1] / ".env"
        preferred_order = [
            "Chessboard_x_number",
            "Chessboard_y_number",
            "Chessboard_cell_size",
            "Translation_delta",
            "Angle_delta",
            "Aruco_tag_size",
            "Robot_IP",
        ]
        existing_lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
        pending = {key: values[key] for key in preferred_order if key in values}
        output = []

        for line in existing_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in line:
                output.append(line)
                continue

            key = line.split("=", 1)[0].strip()
            if key in pending:
                output.append(f"{key} = {pending.pop(key)}")
            else:
                output.append(line)

        for key in preferred_order:
            if key in pending:
                output.append(f"{key} = {pending.pop(key)}")

        env_path.write_text("\n".join(output) + "\n", encoding="utf-8")

    def _on_camera_started(self, show_message=True):
        self.camera_starting = False
        self.camera_on = True
        self._set_toggle_checked(self.connect_camera, True)
        if show_message:
            self._show_flyout(InfoBarIcon.SUCCESS, "Success", "Camera connected successfully !", self.connect_camera)

    def _on_camera_error(self, message):
        self._stop_camera()
        self._set_toggle_checked(self.connect_camera, False)
        self._show_flyout(InfoBarIcon.ERROR, "Camera Error", message, self.connect_camera)

    def _stop_camera(self, keep_toggle=False):
        if self.camera and self.camera.isRunning():
            self.camera.stop()
            self.camera.wait(2000)
        self.camera = None
        self.camera_starting = False
        self.camera_on = False
        if not keep_toggle:
            self._set_toggle_checked(self.connect_camera, False)

    def _disconnect_robot(self):
        self.robot_timer.stop()
        if self.ur_dash:
            try:
                self.ur_dash.close()
            except Exception:
                pass
        if self.ur_cmd:
            try:
                self.ur_cmd.close()
            except Exception:
                pass
        self.ur_dash = None
        self.ur_cmd = None
        self._set_toggle_checked(self.connect_robot, False)
        self._set_robot_settings_enabled(True)

    def _stop_robot_motion(self, show_error=False):
        errors = []
        if self.ur_cmd:
            try:
                self.ur_cmd.stop_motion()
            except Exception as e:
                errors.append(str(e))
        if show_error and errors and not self._closing:
            self._show_flyout(InfoBarIcon.ERROR, "Stop Error", "; ".join(errors), self.start)

    def _set_robot_settings_enabled(self, enabled):
        self.robot_ip.setEnabled(enabled)
        self.robot_type.setEnabled(enabled)

    def _set_calibration_controls_enabled(self, enabled):
        self.mount_type.setEnabled(enabled)
        self.target_type.setEnabled(enabled)
        self.calibration_algorithm.setEnabled(enabled)
        self.camera_id.setEnabled(enabled)
        robot_settings_enabled = enabled and not self.ur_cmd
        self.robot_ip.setEnabled(robot_settings_enabled)
        self.robot_type.setEnabled(robot_settings_enabled)
        self.connect_robot.setEnabled(enabled)
        self.connect_camera.setEnabled(enabled)
        self.settings.setEnabled(enabled)

    def _set_start_button_running(self, running):
        self.start.setText("Stop" if running else "Start")
        self.start.setStyleSheet(START_RUNNING_STYLE if running else "")

    @staticmethod
    def _set_toggle_checked(button, checked):
        if not hasattr(button, "setChecked"):
            return
        was_blocked = button.blockSignals(True)
        button.setChecked(checked)
        button.blockSignals(was_blocked)

    def closeEvent(self, event):
        self._closing = True
        if self.calibration_worker:
            self.calibration_worker.cancel()
            self._stop_robot_motion()
            self.thread_pool.waitForDone(5000)
        self.robot_timer.stop()
        self._disconnect_robot()
        self._stop_camera()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.pos().y() <= 80:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _bind_slots(self):
        self.connect_robot.clicked.connect(self.handle_robot_connection)
        self.connect_camera.clicked.connect(self.handle_camera_connection)
        self.start.clicked.connect(self.handle_start_button)
        self.settings.clicked.connect(self._open_settings_dialog)
        self.copyMatrix.clicked.connect(self._copy_result_matrix)
        self.exit.clicked.connect(self.close)
        self.minimize.clicked.connect(self.showMinimized)
        self.target_type.currentIndexChanged.connect(self._update_target_type)
        self.camera_id.currentIndexChanged.connect(self._update_camera_id)
        self.robot_timer.timeout.connect(self._update_robot_status)

    def _init_window(self):
        self.setWindowTitle("Hand-Eye Calibration")
        self.setWindowFlag(Qt.FramelessWindowHint)

        self._center_window()
        self._add_combobox_items()
        self._add_icons()

    def _add_combobox_items(self):
        self.target_type.addItems(["Chessboard", "Aruco"])
        self.mount_type.addItems(["Eye-in-Hand", "Eye-to-Hand"])
        self.calibration_algorithm.addItems(["OpenCV/Tsai"])
        self.robot_type.addItems(["UR5e", "UR3e", "UR10e"])

        try:
            import pyrealsense2 as rs

            ctx = rs.context()
            devices = ctx.query_devices()
            device_ids = [dev.get_info(rs.camera_info.serial_number) for dev in devices]
        except Exception:
            device_ids = []
        self.camera_id.addItems(device_ids)

    def _add_icons(self):
        self.exit.setIcon(FIF.CLOSE)
        self.minimize.setIcon(FIF.REMOVE)
        self.connect_robot.setIcon(FIF.ROBOT)
        self.connect_camera.setIcon(FIF.VIEW)

    def _show_flyout(self, icon, title, content, button):
        content = self._format_flyout_content(content)
        Flyout.create(
            icon=icon,
            title=title,
            content=content,
            target=button,
            parent=self,
            aniType=FlyoutAnimationType.PULL_UP,
        )

    def _show_validation_result(self, file_name, result, report):
        quality = report.get("quality", "WARN")
        report_name = file_name.replace("calibration_result_", "calibration_validation_").replace(".csv", ".json")
        message = (
            f"{quality} | "
            f"T rms/max {report['translation_rms_mm']:.1f}/{report['translation_max_mm']:.1f} mm | "
            f"R rms/max {report['rotation_rms_deg']:.1f}/{report['rotation_max_deg']:.1f} deg | "
            f"Report: {report_name}"
        )
        self._set_result_panel(result, quality, report)
        if quality == "OK":
            return
        elif quality == "FAIL":
            self._show_flyout(InfoBarIcon.ERROR, "Validation Failed", message, self.start)
        else:
            self._show_flyout(InfoBarIcon.WARNING, "Validation Warning", message, self.start)

    def _set_calibration_message(self, status, detail=""):
        status_text = {
            "In progress": "Calibrating",
            "Finished": "Finished",
            "Stop": "Stopped",
            "Waiting": "Waiting",
        }.get(str(status), str(status))

        detail_text = ""
        if status_text == "Finished":
            lines = [line.strip() for line in str(detail).splitlines() if line.strip()]
            files = [line.split(":", 1)[1].strip() for line in lines if ":" in line]
            detail_text = "\n".join(files or lines)

        if hasattr(self, "calibrationStatusContent"):
            self.calibrationStatusContent.setText(status_text)
        if hasattr(self, "calibrationMessageContent"):
            self.calibrationMessageContent.setText(detail_text)

    def _clear_result_panel(self):
        self.latest_result_matrix = None
        if hasattr(self, "resultMatrix"):
            self.resultMatrix.setText("--")
        if hasattr(self, "copyMatrix"):
            self.copyMatrix.setEnabled(False)
        if hasattr(self, "resultQuality"):
            self.resultQuality.setProperty("empty", True)
            self.resultQuality.style().unpolish(self.resultQuality)
            self.resultQuality.style().polish(self.resultQuality)
            self.resultQuality.setText("--")
        if hasattr(self, "resultSummary"):
            self.resultSummary.setText("")

    def _set_result_panel(self, result, quality, report):
        self.latest_result_matrix = np.asarray(result, dtype=float).copy()
        if hasattr(self, "resultMatrix"):
            self.resultMatrix.setText(self._format_result_matrix(result))
        if hasattr(self, "copyMatrix"):
            self.copyMatrix.setEnabled(True)
        if hasattr(self, "resultQuality"):
            self.resultQuality.setProperty("empty", False)
            self.resultQuality.style().unpolish(self.resultQuality)
            self.resultQuality.style().polish(self.resultQuality)
            self.resultQuality.setText(str(quality))
        if hasattr(self, "resultSummary"):
            self.resultSummary.setText(
                '<table cellspacing="0" cellpadding="0">'
                "<tr>"
                '<td style="color:#64748B; font-weight:800; padding-right:8px;">T rms/max</td>'
                f'<td style="color:#334155; font-weight:800;">'
                f"{report['translation_rms_mm']:.1f}/{report['translation_max_mm']:.1f} mm"
                "</td>"
                "</tr>"
                "<tr>"
                '<td style="color:#64748B; font-weight:800; padding-right:8px;">R rms/max</td>'
                f'<td style="color:#334155; font-weight:800;">'
                f"{report['rotation_rms_deg']:.1f}/{report['rotation_max_deg']:.1f} deg"
                "</td>"
                "</tr>"
                "</table>"
            )

    @staticmethod
    def _format_result_matrix(matrix):
        matrix = np.asarray(matrix)
        return "\n".join(" ".join(f"{value:>8.4g}" for value in row) for row in matrix)

    def _copy_result_matrix(self):
        if self.latest_result_matrix is None:
            return
        QApplication.clipboard().setText(self._format_python_matrix(self.latest_result_matrix))
        self._show_flyout(InfoBarIcon.SUCCESS, "Copied", "Matrix copied as Python np.array.", self.copyMatrix)

    @staticmethod
    def _format_python_matrix(matrix):
        matrix = np.asarray(matrix, dtype=float)
        rows = []
        for row in matrix:
            values = ", ".join(f"{value:.12g}" for value in row)
            rows.append(f"    [{values}]")
        return "np.array([\n" + ",\n".join(rows) + "\n], dtype=float)"

    @staticmethod
    def _format_flyout_content(content, width=42, max_lines=4):
        content = " ".join(str(content).split())
        lines = textwrap.wrap(content, width=width, break_long_words=True, break_on_hyphens=False)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = textwrap.shorten(lines[-1], width=width, placeholder="...")
        return "\n".join(lines)

    @staticmethod
    def _format_progress_message(current, total, message):
        if message.startswith("Pose"):
            return f"Pose {current}/{total}"
        if message.startswith("Collected "):
            return f"{message} ({current}/{total} poses)"
        if message.startswith("Pose skipped"):
            return f"{message} ({current}/{total})"
        if message.startswith("Target not detected"):
            return f"Target not detected ({current}/{total})"
        return f"{message} ({current}/{total})"

    def _center_window(self):
        desktop = QApplication.desktop().availableGeometry()
        w, h = desktop.width(), desktop.height()
        self.move(w // 2 - self.width() // 2, h // 2 - self.height() // 2)


class CameraThread(QThread):
    camera_started = pyqtSignal()
    camera_image = pyqtSignal(np.ndarray)
    M_target_to_camera = pyqtSignal(np.ndarray)
    error = pyqtSignal(str)

    def __init__(self, chess_x, chess_y, square_size, aruco_size, camera_id=None):
        super().__init__()
        self.rs_camera = None
        self.calibration_method = "Chessboard"
        self._running = False
        self.chess_x = chess_x
        self.chess_y = chess_y
        self.square_size = square_size
        self.aruco_size = aruco_size
        self.camera_id = camera_id
        self._method_lock = threading.RLock()

    def set_calibration_method(self, method):
        with self._method_lock:
            self.calibration_method = method

    def _get_calibration_method(self):
        with self._method_lock:
            return self.calibration_method

    def stop(self):
        self._running = False

    def run(self):
        self._running = True
        try:
            self.rs_camera = RSApplication(self.camera_id)
            self.rs_camera.start()
            self.camera_started.emit()

            while self._running:
                M_t2c = np.zeros((4, 4))
                M_t2c[3, 3] = 1
                img = None
                try:
                    _, img = self.rs_camera.get_frame()
                    calibration_method = self._get_calibration_method()
                    if calibration_method == "Chessboard":
                        M_t2c, img = self.rs_camera.detect_chessboard(
                            img,
                            self.chess_x,
                            self.chess_y,
                            self.square_size,
                        )
                    elif calibration_method == "Aruco":
                        M_t2c, img = self.rs_camera.detect_aruco(img, self.aruco_size)
                    else:
                        raise ValueError(f"Unsupported target type: {calibration_method}")
                except Exception as e:
                    if img is None:
                        img = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(img, str(e), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
                    self.M_target_to_camera.emit(M_t2c)
                else:
                    self.M_target_to_camera.emit(M_t2c)
                finally:
                    self.camera_image.emit(img)
                self.msleep(10)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            try:
                if self.rs_camera:
                    self.rs_camera.close()
            except Exception:
                pass
