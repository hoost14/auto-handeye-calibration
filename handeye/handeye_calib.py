#!/usr/bin/env python
# -*- coding: utf-8 -*-

import cv2
import numpy as np
import transforms3d as tfs
from util.log import LogUtil


class HandeyeCalibration:
    def __init__(self, hand, eye, method="Eye-in-Hand"):
        self.hand = hand
        self.eye = eye
        self.method = method

        # init logger
        log = LogUtil("calibration")
        log.logger_init()
        self.logger = log.logger
        self.logger.info(f"Method: {self.method}")
        self.logger.info(f"Hand poses: {self.hand}")
        self.logger.info(f"Eye poses: {self.eye}")

    def calibrate(self):
        if self.method == "Eye-in-Hand":
            R_gripper_to_base, T_gripper_to_base = self._gripper_to_base()
            R_target_to_camera, T_target_to_camera = self._target_to_camera()
            R_camera_to_gripper, T_camera_to_gripper = cv2.calibrateHandEye(R_gripper_to_base, T_gripper_to_base, R_target_to_camera, T_target_to_camera, cv2.CALIB_HAND_EYE_TSAI)
            M_camera_to_gripper = tfs.affines.compose(np.squeeze(T_camera_to_gripper), R_camera_to_gripper, [1, 1, 1])
            self.logger.info(f"M from camera to gripper: {M_camera_to_gripper}")
            return M_camera_to_gripper
        elif self.method == "Eye-to-Hand":
            R_base_to_gripper, T_base_to_gripper = self._base_to_gripper()
            R_target_to_camera, T_target_to_camera = self._target_to_camera()
            R_camera_to_base, T_camera_to_base = cv2.calibrateHandEye(R_base_to_gripper, T_base_to_gripper, R_target_to_camera, T_target_to_camera, cv2.CALIB_HAND_EYE_TSAI)
            M_camera_to_base = tfs.affines.compose(np.squeeze(T_camera_to_base), R_camera_to_base, [1, 1, 1])
            self.logger.info(f"M from camera to base: {M_camera_to_base}")
            return M_camera_to_base

    def validate_result(self, calibration_matrix):
        """
        Validate calibration by checking whether the physically fixed transform stays consistent.

        Eye-in-Hand:
            base_T_target = base_T_gripper * gripper_T_camera * camera_T_target

        Eye-to-Hand:
            gripper_T_target = inv(base_T_gripper) * base_T_camera * camera_T_target
        """
        residual_poses = []
        for hand_pose, eye_pose in zip(self.hand, self.eye):
            base_T_gripper = self._pose_to_matrix(hand_pose)
            camera_T_target = self._pose_to_matrix(eye_pose)

            if self.method == "Eye-in-Hand":
                residual_pose = base_T_gripper @ calibration_matrix @ camera_T_target
            elif self.method == "Eye-to-Hand":
                residual_pose = np.linalg.inv(base_T_gripper) @ calibration_matrix @ camera_T_target
            else:
                raise ValueError(f"Invalid calibration method: {self.method}")

            residual_poses.append(residual_pose)

        translations = np.array([pose[:3, 3] for pose in residual_poses])
        rotations = np.array([pose[:3, :3] for pose in residual_poses])
        mean_translation = translations.mean(axis=0)
        mean_rotation = self._average_rotation(rotations)

        translation_errors = np.linalg.norm(translations - mean_translation, axis=1)
        rotation_errors = np.array([self._rotation_angle(mean_rotation.T @ rotation) for rotation in rotations])

        report = {
            "method": self.method,
            "sample_count": len(residual_poses),
            "translation_rms_mm": float(np.sqrt(np.mean(translation_errors ** 2)) * 1000),
            "translation_mean_mm": float(np.mean(translation_errors) * 1000),
            "translation_max_mm": float(np.max(translation_errors) * 1000),
            "rotation_rms_deg": float(np.degrees(np.sqrt(np.mean(rotation_errors ** 2)))),
            "rotation_mean_deg": float(np.degrees(np.mean(rotation_errors))),
            "rotation_max_deg": float(np.degrees(np.max(rotation_errors))),
        }
        report["quality"] = self._quality_from_report(report)
        self.logger.info(f"Validation report: {report}")
        return report

    @staticmethod
    def _pose_to_matrix(pose):
        rotation = tfs.euler.euler2mat(pose[3], pose[4], pose[5])
        return tfs.affines.compose(pose[0:3], rotation, [1, 1, 1])

    @staticmethod
    def _average_rotation(rotations):
        u, _s, vh = np.linalg.svd(np.sum(rotations, axis=0))
        rotation = u @ vh
        if np.linalg.det(rotation) < 0:
            u[:, -1] *= -1
            rotation = u @ vh
        return rotation

    @staticmethod
    def _rotation_angle(rotation):
        cos_theta = (np.trace(rotation) - 1) / 2
        return float(np.arccos(np.clip(cos_theta, -1.0, 1.0)))

    @staticmethod
    def _quality_from_report(report):
        if report["translation_max_mm"] > 50 or report["rotation_max_deg"] > 10:
            return "FAIL"
        if report["translation_rms_mm"] > 10 or report["rotation_rms_deg"] > 3:
            return "WARN"
        return "OK"

    def _target_to_camera(self):
        R_target_to_camera = []
        T_target_to_camera = []
        for pose in self.eye:
            rotation = tfs.euler.euler2mat(pose[3], pose[4], pose[5])
            M_target_to_camera = tfs.affines.compose(pose[0:3], rotation, [1, 1, 1])
            R_target_to_camera.append(M_target_to_camera[0:3, 0:3])
            T_target_to_camera.append(M_target_to_camera[0:3, 3])
        return R_target_to_camera, T_target_to_camera

    def _gripper_to_base(self):
        R_gripper_to_base = []
        T_gripper_to_base = []
        for pose in self.hand:
            rotation = tfs.euler.euler2mat(pose[3], pose[4], pose[5])
            M_gripper_to_base = tfs.affines.compose(pose[0:3], rotation, [1, 1, 1])
            R_gripper_to_base.append(M_gripper_to_base[0:3, 0:3])
            T_gripper_to_base.append(M_gripper_to_base[0:3, 3])
        return R_gripper_to_base, T_gripper_to_base

    def _base_to_gripper(self):
        R_base_to_gripper = []
        T_base_to_gripper = []
        for pose in self.hand:
            rotation = tfs.euler.euler2mat(pose[3], pose[4], pose[5])
            M_gripper_to_base = tfs.affines.compose(pose[0:3], rotation, [1, 1, 1])
            R_gripper_to_base = M_gripper_to_base[0:3, 0:3]
            T_gripper_to_base = M_gripper_to_base[0:3, 3]

            R_base_to_gripper_matrix = R_gripper_to_base.T
            T_base_to_gripper_vector = -R_base_to_gripper_matrix @ T_gripper_to_base
            R_base_to_gripper.append(R_base_to_gripper_matrix)
            T_base_to_gripper.append(T_base_to_gripper_vector)
        return R_base_to_gripper, T_base_to_gripper
