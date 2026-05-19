#!/usr/bin/env python
# -*- coding: utf-8 -*-

import socket
import threading
import time
from typing import List
import numpy as np

from util.coordinate_trans import rpy2rv
from util.log import LogUtil

import rtde_control
import rtde_receive


class URClient:
    def __init__(self, ip, port):
        self.ip = ip
        self.port = port
        self.socket_robot = 0
        self._socket_lock = threading.RLock()

        if self.port == 29999 or self.port == 30003:
            try:
                self.socket_robot = socket.socket()
                self.socket_robot.settimeout(1)
                self.socket_robot.connect((self.ip, self.port))
                self.socket_robot.recv(1024) if self.port == 29999 else None
            except socket.error:
                raise Exception(f"Unable to set socket connection use port {self.port} !")
            else:
                # init logger
                log = LogUtil("API")
                log.logger_init()
                self.logger = log.logger

    def send_data(self, string):
        self.logger.info(f"Send data: {string}")
        with self._socket_lock:
            self.socket_robot.send(str.encode(string, 'utf-8'))

    def wait_reply(self):
        """
        Read the return value
        """
        with self._socket_lock:
            data = self.socket_robot.recv(1024)
        data_str = str(data, "utf-8")
        self.logger.info(f"Receive data: {data_str}")
        return data_str

    def close(self):
        """
        Close the port
        """
        with self._socket_lock:
            if self.socket_robot != 0:
                self.socket_robot.close()
                self.socket_robot = 0

    def __del__(self):
        self.close()


class URDashboard(URClient):
    """
    Define UR Dashboard Server Commands

    Official Documentation:
    https://www.universal-robots.com/articles/ur/dashboard-server-e-series-port-29999/
    """

    def PowerOn(self):
        """
        Power on the robot
        """
        self.send_data("power on\n")
        return self.wait_reply()

    def PowerOff(self):
        """
        Power off the robot
        """
        self.send_data("power off\n")
        return self.wait_reply()

    def BrakeRelease(self):
        """
        Release the brake
        """
        self.send_data("brake release\n")
        return self.wait_reply()

    def UnlockProtectiveStop(self):
        """
        Unlock the protective stop
        """
        self.send_data("unlock protective stop\n")
        return self.wait_reply()

    def CloseSafetyPopup(self):
        """
        Close the safety popup
        """
        self.send_data("close safety popup\n")
        return self.wait_reply()

    def LoadProgram(self, program_name):
        """
        Load the program
        """
        self.send_data(f"load {program_name}.urp\n")
        return self.wait_reply()

    def Play(self):
        """
        Play the program
        """
        self.send_data("play\n")
        return self.wait_reply()

    def Stop(self):
        """
        Stop the program
        """
        self.send_data("stop\n")
        return self.wait_reply()

    def Pause(self):
        """
        Pause the program
        """
        self.send_data("pause\n")
        return self.wait_reply()

    def Quit(self):
        """
        Closes the connection to the robot
        """
        self.send_data("quit\n")
        return self.wait_reply()

    def Shutdown(self):
        """
        Shutdown and turn off the robot and controller
        """
        self.send_data("shutdown\n")
        return self.wait_reply()

    def Running(self):
        """
        Check if the program is running
        """
        self.send_data("running\n")
        return self.wait_reply()

    def RobotMode(self):
        """
        Get the robot mode
        """
        self.send_data("robotmode\n")
        return self.wait_reply()

    def GetLoadedProgram(self):
        """
        Get the loaded program
        """
        self.send_data("get loaded program\n")
        return self.wait_reply()

    def Popup(self, message):
        """
        Show a popup message on the robot's touch screen
        """
        self.send_data(f"popup {message}\n")
        return self.wait_reply()

    def ClosePopup(self):
        """
        Close the popup message on the robot's touch screen
        """
        self.send_data("close popup\n")
        return self.wait_reply()

    def IsProgramSaved(self):
        """
        Check if the active program is saved
        """
        self.send_data("is program saved\n")
        return self.wait_reply()

    def ProgramState(self):
        """
        Get the program state
        """
        self.send_data("program state\n")
        return self.wait_reply()

    def PolyscopeVersion(self):
        """
        Get the Polyscope version
        """
        self.send_data("PolyscopeVersion\n")
        return self.wait_reply()

    def Version(self):
        """
        Get the version number of the UR software
        """
        self.send_data("version\n")
        return self.wait_reply()

    def SafetyStatus(self):
        """
        Get the safety status
        """
        self.send_data("safetystatus\n")
        return self.wait_reply()

    def LoadInstallation(self, installation_name):
        """
        Load the installation
        """
        self.send_data(f"load installation {installation_name}.installation\n")
        return self.wait_reply()


class URRTInterface:
    """
    Define UR Real-time Interface Commands based on RTDE.
    """

    def __init__(self, ip, frequency=125):
        self.ip = ip
        self.frequency = frequency

        self.rtde_receive = rtde_receive.RTDEReceiveInterface(self.ip)
        self.rtde_control = rtde_control.RTDEControlInterface(self.ip)

    def movej(self, q: List[float], a: float, v: float, t: float = 0, r: float = 0):
        """
        Move to position in joint space
        q: joint position in radians [q1, q2, q3, q4, q5, q6]
        a: joint acceleration of leading axis [rad/s^2]
        v: joint speed of leading axis [rad/s]
        t: time [S]
        r: blend radius [m]
        """
        self.rtde_control.moveJ(q, speed=v, acceleration=a, asynchronous=True)

    def movel(self, p: List[float], a: float, v: float, t: float = 0, r: float = 0):
        """
        Move to position in cartesian space
        p: target pose [x, y, z, rx, ry, rz] (Euler angles in radians)
        a: acceleration [m/s^2]
        v: speed [m/s]
        t: time [S]
        r: blend radius [m]
        """
        p[:3] = [i / 1000 for i in p[:3]]
        rv = rpy2rv(np.array(p[3:]))
        p[3:] = rv
        self.rtde_control.moveL(p, speed=v, acceleration=a, asynchronous=True)

    def servoj(self, q: List[float], t: float, lookahead_time: float, gain: float):
        """
        Online realtime control of joint positions.
        """
        self.rtde_control.servoJ(q, t, lookahead_time, gain)

    def speedj(self, qd: List[float], a: float, t: float = 0):
        """
        Accelerate linearly in joint space and continue with constant joint speed
        """
        self.rtde_control.speedJ(qd, a, t)

    def stopj(self, a: float):
        """
        Decelerate joint speeds to zero
        """
        self.rtde_control.stopJ(a)

    def stop_motion(self, acceleration: float = 1.0):
        """
        Stop the current robot motion using a joint-space deceleration.
        """
        self.stopj(acceleration)

    def set_tcp(self, p: List[float]):
        """
        Set the TCP offset
        """
        p[:3] = [i / 1000 for i in p[:3]]
        self.rtde_control.setTcp(p)

    def get_joint_positions(self) -> List[float]:
        """
        Get the joint positions of the robot in radians [q1, q2, q3, q4, q5, q6]
        """
        return self.rtde_receive.getActualQ()

    def get_tcp_pose(self) -> List[float]:
        """
        Get the pose of the robot [x, y, z, rv_x, rv_y, rv_z]
        """
        tcp_pose = self.rtde_receive.getActualTCPPose()
        tcp_pose[:3] = [round(i * 1000, 2) for i in tcp_pose[:3]]
        return tcp_pose

    def get_robot_mode(self):
        """
        Get the robot mode
        """
        return self.rtde_receive.getRobotMode()

    def wait_arrive_joint(self, q: List[float], timeout=30.0, stop_event=None):
        """
        Wait for the robot to arrive at the target joint position
        """
        start_time = time.monotonic()
        while True:
            if stop_event and stop_event.is_set():
                try:
                    self.stop_motion()
                except Exception:
                    pass
                raise InterruptedError("Robot motion canceled")
            current_q = self.get_joint_positions()
            if all(abs(current_q[i] - q[i]) < 0.02 for i in range(6)):
                return
            if timeout and time.monotonic() - start_time > timeout:
                raise TimeoutError("Timed out waiting for joints to reach target")
            time.sleep(0.02)

    def wait_arrive_cartesian(self, pose: List[float], timeout=30.0, stop_event=None):
        """
        Wait for the robot to arrive at the target pose
        """
        target_rot = rpy2rv(np.array(pose[3:]))
        start_time = time.monotonic()
        while True:
            if stop_event and stop_event.is_set():
                try:
                    self.stop_motion()
                except Exception:
                    pass
                raise InterruptedError("Robot motion canceled")
            current_pose = self.get_tcp_pose()
            if all(abs(current_pose[i] - pose[i]) < 0.5 for i in range(3)) and \
               all(abs(current_pose[i+3] - target_rot[i]) < 0.02 for i in range(3)):
                return
            if timeout and time.monotonic() - start_time > timeout:
                raise TimeoutError("Timed out waiting for cartesian target")
            time.sleep(0.02)

    def close(self):
        """
        Close the RTDE connections
        """
        if hasattr(self, "rtde_control") and self.rtde_control:
            try:
                self.rtde_control.stopScript()
            except Exception:
                pass
            self.rtde_control.disconnect()
            self.rtde_control = None
        if hasattr(self, "rtde_receive") and self.rtde_receive:
            self.rtde_receive.disconnect()
            self.rtde_receive = None

    def __del__(self):
        self.close()
