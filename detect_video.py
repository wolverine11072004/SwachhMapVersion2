# detect_video.py
import cv2
from detector import WasteDetector
import os

VIDEO_PATH = "sample_cctv.mp4"   # put a short test video here
OUTPUT_PATH = "output_demo.mp4"

def run_video(video_path=VIDEO_PATH, out_path=OUTPUT_PATH, skip_frames=6):
    det = WasteDetector(conf=0.35)
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print("Cannot open video:", video_path)
        return
    fps = cap.get(cv2.CAP_PROP_FPS) or 20.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    writer = cv2.VideoWriter(out_path, fourcc, fps/skip_frames, (w,h))

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        # only process every skip_frames for speed
        if frame_idx % skip_frames == 0:
            dets = det.detect_image(frame)
            annotated = det.annotate(frame, dets)
            writer.write(annotated)
            print(f"Frame {frame_idx}: {len(dets)} detections")
        frame_idx += 1

    cap.release()
    writer.release()
    print("Saved demo video:", out_path)

if _name_ == "_main_":
    run_video()