"""
Single script to generate robot URDF and MJCF from Onshape.
Combines base.yaml + metadata.json to create a complete robot model.
"""

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import cast

from omegaconf import OmegaConf
from omegaconf.base import SCMode
from onshape.onshape.config import ActuatorMetadata, ConverterConfig, JointMetadata
from onshape.onshape.download import download
from onshape.onshape.postprocess import postprocess

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def load_base_config(base_yaml_path: Path) -> dict:
    """Load base configuration from YAML file."""
    logger.info(f"Loading base configuration from {base_yaml_path}")
    with open(base_yaml_path, 'r') as f:
        return OmegaConf.load(base_yaml_path)


def load_metadata(metadata_json_path: Path) -> tuple[dict[str, JointMetadata], dict[str, ActuatorMetadata], str | None]:
    """Load joint and actuator metadata from JSON file."""
    logger.info(f"Loading metadata from {metadata_json_path}")
    with open(metadata_json_path, 'r') as f:
        data = json.load(f)
    
    # Load joint metadata (clean invalid fields)
    joint_metadata = {}
    if 'joint_name_to_metadata' in data:
        valid_joint_fields = {
            'actuator_type', 'id', 'nn_id', 'kp', 'kd', 
            'soft_torque_limit', 'min_angle_deg', 'max_angle_deg'
        }
        for name, metadata in data['joint_name_to_metadata'].items():
            # Clean joint metadata by removing invalid fields
            cleaned_metadata = {k: v for k, v in metadata.items() if k in valid_joint_fields}
            joint_metadata[name] = JointMetadata.from_dict(cleaned_metadata)
    
    # Load actuator metadata (clean null values)
    actuator_metadata = {}
    if 'actuator_type_to_metadata' in data:
        for actuator_type, metadata in data['actuator_type_to_metadata'].items():
            # Clean actuator metadata by converting null values to appropriate defaults
            cleaned_metadata = {}
            for key, value in metadata.items():
                if value is None:
                    if key in ['damping', 'frictionloss', 'vin', 'kt', 'R', 'max_pwm', 'error_gain']:
                        cleaned_metadata[key] = 0.0
                    elif key in ['sysid']:
                        cleaned_metadata[key] = ""
                    else:
                        cleaned_metadata[key] = value
                else:
                    cleaned_metadata[key] = value
            actuator_metadata[actuator_type] = ActuatorMetadata.from_dict(cleaned_metadata)
    
    control_frequency = data.get('control_frequency')
    
    logger.info(f"Loaded {len(joint_metadata)} joints and {len(actuator_metadata)} actuators")
    return joint_metadata, actuator_metadata, control_frequency


def create_converter_config(
    document_url: str,
    output_dir: Path,
    base_config: dict,
    joint_metadata: dict[str, JointMetadata],
    actuator_metadata: dict[str, ActuatorMetadata],
    control_frequency: str | None = None
) -> ConverterConfig:
    """Create ConverterConfig by merging base config with metadata."""
    logger.info("Creating converter configuration")
    
    # Start with base ConverterConfig
    raw_cfg = OmegaConf.structured(ConverterConfig)
    raw_cfg.output_dir = str(output_dir)
    raw_cfg.document_url = document_url
    raw_cfg.urdf_path = str(output_dir / "robot.urdf")  # Placeholder, will be updated after download
    
    # Merge base configuration
    raw_cfg = OmegaConf.merge(raw_cfg, base_config)
    
    # Add metadata
    raw_cfg.joint_metadata = joint_metadata if joint_metadata else None
    raw_cfg.actuators_metadata = actuator_metadata if actuator_metadata else None
    
    # Add control frequency if available
    if control_frequency:
        raw_cfg.control_frequency = control_frequency
    
    # Convert to proper ConverterConfig instance
    return cast(
        ConverterConfig,
        OmegaConf.to_container(
            raw_cfg,
            resolve=False,
            throw_on_missing=True,
            structured_config_mode=SCMode.INSTANTIATE,
        ),
    )


async def generate_robot(
    document_url: str,
    base_yaml_path: Path = Path("base.yaml"),
    metadata_json_path: Path = Path("metadata.json"),
    output_dir: Path = Path("output")
) -> None:
    """Generate robot URDF and MJCF from Onshape."""
    logger.info("🚀 Starting robot generation")
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load configurations
    base_config = load_base_config(base_yaml_path)
    joint_metadata, actuator_metadata, control_frequency = load_metadata(metadata_json_path)
    
    # Create converter config
    config = create_converter_config(
        document_url=document_url,
        output_dir=output_dir,
        base_config=base_config,
        joint_metadata=joint_metadata,
        actuator_metadata=actuator_metadata,
        control_frequency=control_frequency
    )
    
    # Download URDF from Onshape
    logger.info("📥 Downloading URDF from Onshape")
    document_info = await download(
        document_url=config.document_url,
        output_dir=config.output_dir,
        config=config,
    )
    
    # Post-process to create MJCF
    logger.info("🔄 Converting URDF to MJCF")
    urdf_path = document_info.urdf_info.urdf_path
    config.urdf_path = str(urdf_path)
    
    await postprocess(
        urdf_path=urdf_path,
        config=config,
    )
    
    logger.info("✅ Robot generation complete!")
    logger.info(f"📄 URDF: {urdf_path}")
    logger.info(f"📄 MJCF: {urdf_path.with_suffix('.mjcf')}")
    logger.info(f"📁 Meshes: {urdf_path.parent / 'meshes'}")


def main():
    """Main entry point."""
    if len(sys.argv) != 2:
        print("Usage: python3 generate_robot.py <onshape_document_url>")
        print("Example: python3 generate_robot.py https://cad.onshape.com/documents/...")
        sys.exit(1)
    
    document_url = sys.argv[1]
    
    try:
        asyncio.run(generate_robot(document_url))
    except Exception as e:
        logger.error(f"❌ Robot generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
