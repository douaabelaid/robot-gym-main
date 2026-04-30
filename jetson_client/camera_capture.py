"""
camera_capture.py - OAK-D Lite camera capture for Jetson Nano
Wraps DepthAI pipeline with CameraCapture interface
expected by jetson_client/main.py
"""

import cv2
import depthai as dai
import time


class CameraCapture:
    """OAK-D Lite camera capture using DepthAI."""

    def __init__(self, config: dict = None):
        self.config  = config or {}
        self.width   = self.config.get('width',  640)
        self.height  = self.config.get('height', 480)
        self.fps     = self.config.get('fps',     30)
        self.device  = None
        self.queue   = None
        self._setup_pipeline()

    def _setup_pipeline(self):
        try:
            self.pipeline = dai.Pipeline()

            cam = self.pipeline.createColorCamera()
            cam.setPreviewSize(self.width, self.height)
            cam.setInterleaved(False)
            cam.setFps(self.fps)
            cam.setBoardSocket(dai.CameraBoardSocket.RGB)

            xout = self.pipeline.createXLinkOut()
            xout.setStreamName("rgb")
            cam.preview.link(xout.input)

            self.device = dai.Device(self.pipeline)
            self.queue  = self.device.getOutputQueue(
                name="rgb", maxSize=4, blocking=False
            )
            print(f"OAK-D Lite ready: {self.width}x{self.height} @ {self.fps}fps")

        except Exception as e:
            print(f"ERROR: OAK-D Lite init failed: {e}")
            self.device = None
            self.queue  = None

    def get_frame(self):
        """Returns a frame or None if not available."""
        if self.queue is None:
            time.sleep(0.1)
            return None
        try:
            packet = self.queue.tryGet()
            if packet is None:
                return None
            return packet.getCvFrame()
        except Exception as e:
            print(f"Camera read error: {e}")
            return None

    def should_display(self):
        """Returns True only if a display is available."""
        import os
        return os.environ.get('DISPLAY', '') != ''

    def release(self):
        if self.device:
            self.device.close()
            print("OAK-D Lite released")
