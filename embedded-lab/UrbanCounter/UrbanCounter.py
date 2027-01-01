import subprocess
import datetime

from picamera2 import Picamera2
from ultralytics import YOLO

import cv2
import numpy as np
import csv

WIDTH = 1280
HEIGHT = 720
FPS = 30
PORT = 8888


# ============================================================
# ZONELE DE ARMARE
# ============================================================

arming_in = np.array([
    [690, 510],   # A
    [750, 500],   # B
    [800, 560],   # C
    [720, 580],   # D
], dtype=np.int32)


arming_out = np.array([
    [520, 500],   # A
    [610, 480],   # B
    [650, 520],   # C
    [530, 540],   # D
], dtype=np.int32)


def main() -> None:

    # Contoarele efective
    counts_in = 0
    counts_out = 0

    # ID-uri aflate momentan în starea ARMED
    car_at_in = set()
    car_at_out = set()

    # ID-uri care au fost deja numărate
    counted_in = set()
    counted_out = set()


    # ========================================================
    # YOLO
    # ========================================================

    model = YOLO("yolov8n.pt")


    # ========================================================
    # CAMERA
    # ========================================================

    picam2 = Picamera2()

    camera_config = picam2.create_video_configuration(
        main={
            "size": (WIDTH, HEIGHT),
            "format": "RGB888",
        },
        controls={
            "FrameRate": 30,
        },
    )

    picam2.configure(camera_config)
    picam2.start()


    # ========================================================
    # FFMPEG
    # ========================================================

    ffmpeg_command = [
        "ffmpeg",
        "-loglevel", "error",

        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-video_size", f"{WIDTH}x{HEIGHT}",
        "-framerate", str(FPS),
        "-i", "pipe:0",

        "-an",

        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-pix_fmt", "yuv420p",

        "-f", "mpegts",

        f"tcp://0.0.0.0:{PORT}?listen=1",
    ]


    ffmpeg = subprocess.Popen(
        ffmpeg_command,
        stdin=subprocess.PIPE,
    )


    print(f"Server pornit pe tcp://0.0.0.0:{PORT}")
    print("Conectează-te acum cu ffplay de pe Mac.")
    print("Oprire: Ctrl+C")


    try:

        # ====================================================
        # LOOP PRINCIPAL
        # ====================================================

        while True:

            frame = picam2.capture_array()


            # =================================================
            # TRACKING
            # =================================================

            results = model.track(
                frame,
                classes=[0, 1, 2, 3, 4, 5, 6, 7],
                conf=0.25,
                persist=True,
                verbose=False,
            )


            annotated_frame = results[0].plot()

            boxes = results[0].boxes


            # =================================================
            # DESENĂM POLIGOANELE
            # =================================================

            cv2.polylines(
                annotated_frame,
                [arming_in],
                True,
                (0, 0, 255),
                4
            )


            cv2.polylines(
                annotated_frame,
                [arming_out],
                True,
                (0, 0, 255),
                4
            )


            # =================================================
            # PROCESĂM FIECARE BOX
            # =================================================

            for box in boxes:

                x1, y1, x2, y2 = box.xyxy[0]

                x_mid = (x1 + x2) / 2
                y_mid = (y1 + y2) / 2

                x_center = int(x_mid)
                y_center = int(y_mid)


                # Centrul bounding box-ului
                cv2.circle(
                    annotated_frame,
                    (x_center, y_center),
                    5,
                    (0, 255, 0),
                    -1
                )


                # Uneori trackerul poate întoarce box fără ID
                if box.id is None:
                    continue


                track_id = int(box.id[0])


                # =================================================
                # IN - ARMARE
                # =================================================

                if cv2.pointPolygonTest(
                    arming_in,
                    (x_center, y_center),
                    False
                ) >= 0:

                    if (
                        track_id not in car_at_in
                        and track_id not in counted_in
                    ):

                        car_at_in.add(track_id)

                        current_time = (
                            datetime.datetime.now()
                            .strftime("%Y-%m-%d %H:%M:%S")
                        )

                        print(
                            "ARMED IN:",
                            track_id,
                            "X:",
                            x_center,
                            "Y:",
                            y_center,
                            "TIME:",
                            current_time
                        )


                # =================================================
                # IN - CONFIRMARE
                # =================================================

                if (
                    track_id in car_at_in
                    and y_center < 530
                ):

                    counts_in += 1

                    # Marcăm ID-ul ca deja numărat
                    counted_in.add(track_id)

                    # Nu mai este doar armat
                    car_at_in.discard(track_id)

                    current_time = (
                        datetime.datetime.now()
                        .strftime("%Y-%m-%d %H:%M:%S")
                    )

                    print(
                        "IN:",
                        counts_in,
                        "ID:",
                        track_id,
                        "TIME:",
                        current_time
                    )

                    with open("events_log.csv" , "a", newline="") as file:
                      writer = csv.writer(file)

                      writer.writerow([
                        current_time,
                        "IN",
                        track_id,
                        counts_in,
                        counts_out
                   ])

                # =================================================
                # OUT - ARMARE
                # =================================================

                if cv2.pointPolygonTest(
                    arming_out,
                    (x_center, y_center),
                    False
                ) >= 0:

                    if (
                        track_id not in car_at_out
                        and track_id not in counted_out
                    ):

                        car_at_out.add(track_id)

                        current_time = (
                            datetime.datetime.now()
                            .strftime("%Y-%m-%d %H:%M:%S")
                        )

                        print(
                            "ARMED OUT:",
                            track_id,
                            "X:",
                            x_center,
                            "Y:",
                            y_center,
                            "TIME:",
                            current_time
                        )


                # =================================================
                # OUT - CONFIRMARE
                # =================================================

                if (
                    track_id in car_at_out
                    and y_center > 535
                ):

                    counts_out += 1

                    # Marcăm ID-ul ca deja numărat
                    counted_out.add(track_id)

                    # Nu mai este doar armat
                    car_at_out.discard(track_id)

                    current_time = (
                        datetime.datetime.now()
                        .strftime("%Y-%m-%d %H:%M:%S")
                    )

                    print(
                        "OUT:",
                        counts_out,
                        "ID:",
                        track_id,
                        "TIME:",
                        current_time
                    )

                    with open("events_log.csv", "a", newline="") as file:
                      writer = csv.writer(file)
                      writer.writerow([
                        current_time,
                        "OUT",
                        track_id,
                         counts_in
                    ])


            # =================================================
            # STREAM CĂTRE MAC
            # =================================================

            if ffmpeg.stdin is None:
                raise RuntimeError(
                    "FFmpeg nu are stdin disponibil."
                )


            ffmpeg.stdin.write(
                annotated_frame
                .astype("uint8")
                .tobytes()
            )


    except KeyboardInterrupt:

        print("\nOprire UrbanCounter...")


    except BrokenPipeError:

        print("\nConexiunea FFmpeg s-a închis.")


    finally:

        picam2.stop()

        if ffmpeg.stdin:
            ffmpeg.stdin.close()

        ffmpeg.terminate()

        try:
            ffmpeg.wait(timeout=3)

        except subprocess.TimeoutExpired:
            ffmpeg.kill()


if __name__ == "__main__":
    main()
