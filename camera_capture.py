# camera_capture.py
import depthai as dai

class OakDCapture:
    def __init__(self, width=320, height=240, fps=10):
        self.width = width
        self.height = height
        self.fps = fps
        self.running = False

        # Create pipeline
        self.pipeline = dai.Pipeline()

        cam = self.pipeline.createColorCamera()
        cam.setPreviewSize(self.width, self.height)
        cam.setInterleaved(False)
        cam.setFps(self.fps)
        cam.setBoardSocket(dai.CameraBoardSocket.RGB)

        xout = self.pipeline.createXLinkOut()
        xout.setStreamName("rgb")
        cam.preview.link(xout.input)

        self.cam = cam
        self.xout = xout

    def start(self):
        self.device = dai.Device(self.pipeline)
        self.queue = self.device.getOutputQueue(name="rgb", maxSize=4, blocking=False)
        self.running = True
        print(f"✔ OAK-D Lite started ({self.width}x{self.height} @ {self.fps} fps)")
        return True

    def read(self):
        if not self.running:
            return False, None

        frame = self.queue.tryGet()
        if frame is None:
            return False, None

        return True, frame.getCvFrame()

    def stop(self):
        self.running = False
        print("✔ Camera stopped")