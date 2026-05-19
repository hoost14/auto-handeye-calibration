#!/usr/bin/env python
# -*- coding: utf-8 -*-

import pyrealsense2 as rs
import numpy as np
from typing import Optional

from util.log import LogUtil


class RSCamera:
    def __init__(self, device_id: Optional[str] = None):
        self._device_id = device_id
        self.started = False
        log = LogUtil("API")
        log.logger_init()
        self.logger = log.logger

        ctx = rs.context()
        devices = ctx.query_devices()
        if len(devices) == 0:
            raise Exception("No device is connected. Please connect a RealSense device !")
        if device_id is None:
            self.pipeline = rs.pipeline()
            self.config = rs.config()
        else:
            self.pipeline = rs.pipeline()
            self.config = rs.config()
            self.config.enable_device(device_id)
            self.logger.info(f"Use RealSense device: {device_id}")

        self.config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
        self.config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
        if not self.config.can_resolve(self.pipeline):
            raise Exception("Can't resolve the pipeline configuration !")

        self._init_filters()

    def _init_filters(self):
        """
        Initialize RealSense depth post-processing filters.
        """
        self.decimation = rs.decimation_filter()
        self.decimation.set_option(rs.option.filter_magnitude, 2)

        self.threshold = rs.threshold_filter()
        self.threshold.set_option(rs.option.min_distance, 0.1)
        self.threshold.set_option(rs.option.max_distance, 4.0)

        self.spatial = rs.spatial_filter()
        self.spatial.set_option(rs.option.filter_magnitude, 2)
        self.spatial.set_option(rs.option.filter_smooth_alpha, 0.5)
        self.spatial.set_option(rs.option.filter_smooth_delta, 20)
        self.spatial.set_option(rs.option.holes_fill, 0)

        self.temporal = rs.temporal_filter()
        self.temporal.set_option(rs.option.filter_smooth_alpha, 0.4)
        self.temporal.set_option(rs.option.filter_smooth_delta, 20)
        self.temporal.set_option(rs.option.holes_fill, 2)

        self.depth_to_disparity = rs.disparity_transform(True)
        self.disparity_to_depth = rs.disparity_transform(False)

    def _postprocess_depth(self, depth_frame):
        """
        Apply post-processing filters to a depth frame.
        """
        depth_frame = self.depth_to_disparity.process(depth_frame)
        depth_frame = self.decimation.process(depth_frame)
        depth_frame = self.threshold.process(depth_frame)
        depth_frame = self.spatial.process(depth_frame)
        depth_frame = self.temporal.process(depth_frame)
        return self.disparity_to_depth.process(depth_frame)

    def start(self):
        self.pipeline.start(self.config)
        self.started = True
        self.logger.info("Camera started")

    def get_frame(self):
        """
        Get the depth and color image from the camera
        """
        frames = self.pipeline.wait_for_frames(1000)
        depth_frame = frames.get_depth_frame()
        color_frame = frames.get_color_frame()
        if not color_frame:
            raise RuntimeError("No color frame received from RealSense camera")
        color_image = np.asanyarray(color_frame.get_data())
        return None, color_image

    def get_aligned_frame(self, postprocess=True):
        """
        Get the depth and color image from the camera
        """
        align = rs.align(rs.stream.color)
        frames = self.pipeline.wait_for_frames(1000)
        aligned_frames = align.process(frames)
        depth_frame = aligned_frames.get_depth_frame()
        color_frame = aligned_frames.get_color_frame()
        if not depth_frame or not color_frame:
            raise RuntimeError("No aligned frame received from RealSense camera")
        if postprocess:
            depth_frame = self._postprocess_depth(depth_frame)
        depth_image = np.asanyarray(depth_frame.get_data())
        color_image = np.asanyarray(color_frame.get_data())
        return depth_image, color_image

    def get_intrinsics(self):
        """
        Get the camera intrinsics
        """
        profile = self.pipeline.get_active_profile()
        color_profile = rs.video_stream_profile(profile.get_stream(rs.stream.color))
        intr = color_profile.get_intrinsics()
        camera_matrix = np.array([[intr.fx, 0, intr.ppx], [0, intr.fy, intr.ppy], [0, 0, 1]])
        distortion = np.array(intr.coeffs)
        return camera_matrix, distortion

    def get_depth_scale(self):
        """
        Get the depth scale
        """
        depth_sensor = self.pipeline.get_active_profile().get_device().first_depth_sensor()
        depth_scale = depth_sensor.get_depth_scale()
        return depth_scale

    def close(self):
        if self.started:
            self.pipeline.stop()
            self.started = False
