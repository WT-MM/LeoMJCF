# Simple Robot Generator

A single script to generate robot URDF and MJCF files from Onshape CAD models with proper joint and actuator metadata.

## Make a virtual environment
```
python -m venv .venv
```

## Activate the virtual environment
```
source .venv/bin/activate
```

## Features

- **Single script** - Everything in one `generate_robot.py` file
- **Built-in Onshape utilities** - Uses the official onshape package for robust conversion
- **Automatic metadata handling** - Combines base.yaml + metadata.json seamlessly
- **Professional logging** - Clear progress and error messages
- **Simple usage** - Just provide the Onshape document URL

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Set up Onshape API credentials (optional for testing):
```bash
export ONSHAPE_ACCESS_KEY='your_access_key'
export ONSHAPE_SECRET_KEY='your_secret_key'
```

## Usage

### Quick Start
```bash
python generate_robot.py https://cad.onshape.com/documents/your_document_id
```

Then you can view the MJCF in Mujoco:
```bash
python -m mujoco.viewer --mjcf output/robot.mjcf
```

### What it does
1. Loads `base.yaml` for robot configuration
2. Loads `metadata.json` for joint and actuator metadata
3. Downloads URDF from Onshape
4. Converts URDF to MJCF with proper metadata
5. Generates all files in the `output/` directory

## File Structure

```
├── generate_robot.py     # Single script (main entry point)
├── base.yaml            # Base robot configuration
├── metadata.json        # Joint and actuator metadata
├── requirements.txt     # Python dependencies
└── output/              # Generated files (auto-created)
    ├── robot.urdf       # URDF robot model
    ├── robot.mjcf       # MuJoCo robot model
    └── meshes/          # Robot mesh files
```

## Configuration

### base.yaml
Contains robot-specific settings like:
- Collision mesh settings
- IMU configuration
- Joint parameters
- MJCF metadata

### metadata.json
Contains joint and actuator metadata:
- `joint_name_to_metadata`: Joint control parameters (kp, kd, limits, etc.)
- `actuator_type_to_metadata`: Actuator specifications (torque, gear ratios, etc.)
- `control_frequency`: Control loop frequency

## Example

```bash
# Generate robot from Onshape
python3 generate_robot.py https://cad.onshape.com/documents/0afe0ad929846e06863f474b/w/7f7253794ba1ef46ed6c3598/e/36757297106fbaaad0e637d5
```

## Visualize
To visualize, you can run 
```
python -m mujoco.viewer --mjcf path/to/your/.mjcf
```

## Requirements

- Python 3.11+
- Onshape package
- Valid Onshape document URL
- Optional: Onshape API credentials for private documents
