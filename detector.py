# detector.py
from ultralytics import YOLO
import cv2
import numpy as np
import os

# Use ultralytics yolov8n small model by default (downloads automatically)
DEFAULT_MODEL = "yolov8n.pt"

class WasteDetector:
    def _init_(self, model_path=DEFAULT_MODEL, conf=0.3):
        """
        model_path: path to .pt model or 'yolov8n.pt' for pretrained
        conf: detection confidence threshold
        """
        self.model = YOLO(model_path)
        self.conf = conf

    def detect_image(self, img_bgr):
        """
        img_bgr: OpenCV image (BGR)
        returns: list of detections: [{'xyxy':(x1,y1,x2,y2),'conf':0.9,'cls':0,'label':'...'}]
        """
        results = self.model.predict(source=[img_bgr], conf=self.conf, imgsz=640, verbose=False)
        detections = []
        if len(results) > 0:
            r = results[0]
            # r.boxes is list of Box objects
            for box in r.boxes:
                xyxy = box.xyxy[0].tolist()  # [x1,y1,x2,y2]
                conf = float(box.conf[0])
                cls = int(box.cls[0])
                label = r.names.get(cls, str(cls))
                detections.append({'xyxy': tuple(map(int, xyxy)), 'conf': conf, 'cls': cls, 'label': label})
        return detections

    def annotate(self, img_bgr, detections):
        """Draw detections on image"""
        out = img_bgr.copy()
        for d in detections:
            x1,y1,x2,y2 = d['xyxy']
            cv2.rectangle(out, (x1,y1), (x2,y2), (0,255,0), 2)
            text = f"{d['label']}:{d['conf']:.2f}"
            cv2.putText(out, text, (x1, max(15,y1-5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,0), 1)
        return out

if _name_ == "_main_":
    # quick local test
    import sys
    path = sys.argv[1] if len(sys.argv)>1 else "test.jpg"
    if not os.path.exists(path):
        print("Place a test image named test.jpg or provide path as arg.")
        exit(0)
    det = WasteDetector()
    img = cv2.imread(path)
    dets = det.detect_image(img)
    print("Detections:", dets)
    ann = det.annotate(img, dets)
    cv2.imwrite("annotated_"+os.path.basename(path), ann)
    print("Saved annotated image:", "annotated_"+os.path.basename(path))