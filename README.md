# Auto Hand-Eye Calibration

A PyQt application for automatic hand-eye calibration with Universal Robots e-series robots and Intel RealSense cameras.

![HMI](./img/HMI.png)

## Features

- Eye-in-hand and eye-to-hand calibration workflows
- Chessboard and single ArUco marker target detection
- RealSense camera preview with target pose display
- Universal Robots connection and TCP pose display
- Automatic pose sampling, calibration, and validation
- Result export as CSV plus validation JSON
- UI result panel with matrix display, validation summary, and one-click matrix copy as Python `np.array`

## Safety

This application moves a real robot automatically. Keep the workspace clear, use conservative motion settings, and keep the emergency stop within reach.

## Installation

Clone the repository:

```bash
git clone https://github.com/hoost14/auto-handeye-calibration.git
cd auto-handeye-calibration
```

Create and activate a conda environment:

```bash
conda create -n auto-handeye python=3.10
conda activate auto-handeye
```

Install Python dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Create a local `.env` file:

```bash
cp .env.example .env
```

Edit `.env` directly or use **Settings** in the application. Important values include:

- `Robot_IP`: robot controller IP address
- `Chessboard_x_number`, `Chessboard_y_number`: inner chessboard corner counts
- `Chessboard_cell_size`: chessboard square size in mm
- `Aruco_tag_size`: marker side length in m
- `Translation_delta`, `Angle_delta`: automatic sampling range around the current TCP pose

## Usage

Start the application:

```bash
python main.py
```

Typical workflow:

1. Select robot type, mount type, target type, and camera ID.
2. Connect the robot.
3. Connect the camera and make sure the target is detected.
4. Adjust detailed settings if needed.
5. Click **Start** to run automatic calibration.
6. Review the matrix and validation result.

Click **Stop** during calibration to cancel and stop robot motion.

## Outputs

Successful calibration writes:

- `calibration_result_<camera_id>.csv`
- `calibration_validation_<camera_id>.json`

The result panel also shows the matrix, a validation summary, and a copy button that exports the matrix as a Python-friendly `np.array`.

## Validation

After calibration, the tool checks whether the expected fixed transform is consistent across all collected samples:

- Eye-in-hand: the target pose in the robot base frame should stay fixed.
- Eye-to-hand: the target pose in the robot gripper frame should stay consistent.

For each sample, the app recomputes that fixed pose from the robot pose, target pose, and calibrated matrix. It then reports translation and rotation residuals:

- `translation_rms_mm`, `translation_max_mm`
- `rotation_rms_deg`, `rotation_max_deg`

Quality is classified as:

- `OK`: RMS translation <= 10 mm and RMS rotation <= 3 deg
- `WARN`: RMS exceeds the OK threshold, but max error is still within the fail threshold
- `FAIL`: max translation > 50 mm or max rotation > 10 deg

## License

Apache License 2.0. See [LICENSE](./LICENSE).
