#!/usr/bin/env python
# coding: utf-8

import math
from copy import deepcopy
from itertools import chain

import numpy as np
from transformations.transformations import euler_from_quaternion, quaternion_from_euler, quaternion_multiply

from universal_robot.ur_ik import IK
from universal_robot.ur_ik_filter import generate_homogenous_matrix, joints_filter


IK_Solver = IK()


def _axis_rotation_deltas(angle_rad):
    basis = np.eye(3)
    positive = [quaternion_from_euler(*(axis * angle_rad)) for axis in basis]
    negative = [quaternion_from_euler(*(axis * -angle_rad)) for axis in basis]
    return [list(delta) for delta in chain.from_iterable(zip(positive, negative))]


def generate_poses_around_state(start_pose, translation_delta, angle_delta):
    """
    Generate 19 deterministic candidate poses around the current TCP pose.

    start_pose is [x, y, z, roll, pitch, yaw]. translation_delta uses the same
    length unit as start_pose translation, and angle_delta is expressed in degrees.
    """
    angle_rad = math.radians(angle_delta)
    final_rots = _axis_rotation_deltas(angle_rad)
    final_rots.extend(_axis_rotation_deltas(angle_rad / 2))

    translation_offsets = [
        (translation_delta / 2, 0, 0),
        (-translation_delta / 2, 0, 0),
        (0, translation_delta, 0),
        (0, -translation_delta, 0),
        (0, 0, translation_delta / 3),
        (0, 0, -translation_delta / 3),
    ]

    final_poses = []
    for dx, dy, dz in translation_offsets:
        pose = deepcopy(start_pose)
        pose[0] += dx
        pose[1] += dy
        pose[2] += dz
        final_poses.append(pose)

    final_poses.append(deepcopy(start_pose))

    for rot in final_rots:
        pose = deepcopy(start_pose)
        ori = quaternion_from_euler(pose[3], pose[4], pose[5], axes="sxyz")
        combined_rot = quaternion_multiply([ori[0], ori[1], ori[2], ori[3]], rot)
        pose[3] = combined_rot[0]
        pose[4] = combined_rot[1]
        pose[5] = combined_rot[2]
        pose.append(combined_rot[3])
        pose[3:] = euler_from_quaternion(pose[3:])
        final_poses.append(pose)

    return final_poses


def validate_pose(generated_pose, current_joint_values):
    """
    Return the closest joint-space solution for a generated Cartesian pose.
    """
    pose_matrix = generate_homogenous_matrix(generated_pose)
    ik_solutions = IK_Solver.invKine_Geometric(pose_matrix)
    if not np.all(np.isfinite(ik_solutions)):
        raise ValueError("No finite IK solution found for generated pose")

    valid_poses = joints_filter(current_joint_values, ik_solutions)
    joint_sum_movement = []
    for solution in valid_poses.T:
        solution = np.asarray(solution).flatten()
        total_movement = sum(
            np.minimum(abs(solution[j] - current_joint_values[j]), 2 * np.pi - abs(solution[j] - current_joint_values[j]))
            for j in range(6)
        )
        joint_sum_movement.append(total_movement)

    min_index = joint_sum_movement.index(min(joint_sum_movement))
    return [valid_poses[i, min_index] for i in range(6)]


def is_pose_repeated(generated_pose, pose_list):
    return bool(pose_list) and any(np.allclose(generated_pose, pose, atol=1e-2) for pose in pose_list)
