#!/usr/bin/env python
# coding: utf-8

import numpy as np

def rv2rm(rx, ry, rz):
    theta = np.linalg.norm([rx, ry, rz])
    if theta < 1e-6:
        return np.eye(3)

    kx, ky, kz = rx / theta, ry / theta, rz / theta
    c, s = np.cos(theta), np.sin(theta)
    v = 1 - c

    R = np.zeros((3, 3))
    R[0][0] = kx * kx * v + c
    R[0][1] = kx * ky * v - kz * s
    R[0][2] = kx * kz * v + ky * s

    R[1][0] = ky * kx * v + kz * s
    R[1][1] = ky * ky * v + c
    R[1][2] = ky * kz * v - kx * s

    R[2][0] = kz * kx * v - ky * s
    R[2][1] = kz * ky * v + kx * s
    R[2][2] = kz * kz * v + c
    return R

def rm2rpy(R):
    sy = np.sqrt(R[0][0]**2 + R[1][0]**2)
    singular = sy < 1e-6

    if not singular:
        x = np.arctan2(R[2][1], R[2][2])
        y = np.arctan2(-R[2][0], sy)
        z = np.arctan2(R[1][0], R[0][0])
    else:
        x = np.arctan2(-R[1][2], R[1][1])
        y = np.arctan2(-R[2][0], sy)
        z = 0
    return np.asarray([x, y, z])

def rpy2rm(rpy):
    thetaX, thetaY, thetaZ = rpy
    cx, sx = np.cos(thetaX), np.sin(thetaX)
    cy, sy = np.cos(thetaY), np.sin(thetaY)
    cz, sz = np.cos(thetaZ), np.sin(thetaZ)

    R = np.zeros((3, 3))
    R[0][0] = cz * cy
    R[0][1] = cz * sy * sx - sz * cx
    R[0][2] = cz * sy * cx + sz * sx
    R[1][0] = sz * cy
    R[1][1] = sz * sy * sx + cz * cx
    R[1][2] = sz * sy * cx - cz * sx
    R[2][0] = -sy
    R[2][1] = cy * sx
    R[2][2] = cy * cx
    return R

def rm2rv(R):
    cos_theta = (np.trace(R) - 1) / 2
    theta = np.arccos(np.clip(cos_theta, -1.0, 1.0))
    if abs(theta) < 1e-6:
        return np.zeros(3)

    sin_theta = np.sin(theta)
    if abs(sin_theta) < 1e-12:
        axis = np.sqrt(np.maximum((np.diag(R) + 1) / 2, 0))
        axis[0] = np.copysign(axis[0], R[2][1] - R[1][2])
        axis[1] = np.copysign(axis[1], R[0][2] - R[2][0])
        axis[2] = np.copysign(axis[2], R[1][0] - R[0][1])
        norm = np.linalg.norm(axis)
        return theta * axis / norm if norm > 1e-12 else np.zeros(3)

    K = (1 / (2 * sin_theta)) * np.array([R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]])
    r = theta * K
    return r

def rv2rpy(rx, ry, rz):
    R = rv2rm(rx, ry, rz)
    return rm2rpy(R)

def rpy2rv(rpy):
    R = rpy2rm(rpy)
    return rm2rv(R)
