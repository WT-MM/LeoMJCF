"""
Single script to generate robot URDF and MJCF from Onshape.
Combines base.yaml + metadata.json to create a complete robot model.
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import cast

import colorlogging
from omegaconf import DictConfig, ListConfig, OmegaConf
from omegaconf.base import SCMode

from onshape.onshape.config import ActuatorMetadata, ConverterConfig, JointMetadata
from onshape.onshape.download import download
from onshape.onshape.postprocess import postprocess

logger = logging.getLogger(__name__)


def load_base_config(base_yaml_path: Path) -> DictConfig | ListConfig:
    """Load base configuration from YAML file."""
    logger.info(f"Loading base configuration from {base_yaml_path}")
    return OmegaConf.load(base_yaml_path)


def load_metadata(
    metadata_json_path: Path,
) -> tuple[dict[str, JointMetadata], dict[str, ActuatorMetadata], str | None]:
    """Load joint and actuator metadata from JSON file."""
    logger.info(f"Loading metadata from {metadata_json_path}")
    with metadata_json_path.open("r") as f:
        data = json.load(f)

    joint_metadata: dict[str, JointMetadata] = {}
    if "joint_name_to_metadata" in data:
        valid_joint_fields = {
            "actuator_type",
            "id",
            "nn_id",
            "kp",
            "kd",
            "soft_torque_limit",
            "min_angle_deg",
            "max_angle_deg",
        }
        for name, metadata in data["joint_name_to_metadata"].items():
            cleaned = {k: v for k, v in metadata.items() if k in valid_joint_fields}
            joint_metadata[name] = JointMetadata.from_dict(cleaned)

    actuator_metadata: dict[str, ActuatorMetadata] = {}
    if "actuator_type_to_metadata" in data:
        for actuator_type, metadata in data["actuator_type_to_metadata"].items():
            cleaned: dict[str, object] = {}
            for key, value in metadata.items():
                if value is None:
                    if key in {
                        "damping",
                        "frictionloss",
                        "vin",
                        "kt",
                        "R",
                        "max_pwm",
                        "error_gain",
                    }:
                        cleaned[key] = 0.0
                    elif key in {"sysid"}:
                        cleaned[key] = ""
                    else:
                        cleaned[key] = value
                else:
                    cleaned[key] = value
            actuator_metadata[actuator_type] = ActuatorMetadata.from_dict(cleaned)

    control_frequency = data.get("control_frequency")

    logger.info(
        f"Loaded {len(joint_metadata)} joints and {len(actuator_metadata)} actuators"
    )
    return joint_metadata, actuator_metadata, control_frequency


def create_converter_config(
    document_url: str,
    output_dir: Path,
    base_config: DictConfig | ListConfig,
    joint_metadata: dict[str, JointMetadata],
    actuator_metadata: dict[str, ActuatorMetadata],
    control_frequency: str | None = None,
    no_cache: bool = False,
) -> ConverterConfig:
    """Create ConverterConfig by merging base config with metadata."""
    logger.info("Creating converter configuration")

    # Start with structured ConverterConfig
    raw_cfg = OmegaConf.structured(ConverterConfig)
    raw_cfg.output_dir = str(output_dir)
    raw_cfg.document_url = document_url
    raw_cfg.urdf_path = str(output_dir / "robot.urdf")  # placeholder

    if no_cache:
        raw_cfg.invalidate_cache_after_n_minutes = 0.0

    # Merge base.yaml (must only contain valid ConverterConfig keys)
    raw_cfg = OmegaConf.merge(raw_cfg, base_config)

    # Attach metadata
    raw_cfg.joint_metadata = joint_metadata or None
    raw_cfg.actuators_metadata = actuator_metadata or None

    if control_frequency:
        raw_cfg.control_frequency = control_frequency

    # Instantiate real ConverterConfig dataclass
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
    output_dir: Path = Path("output"),
    no_cache: bool = False,
) -> None:
    """Generate robot URDF and MJCF from Onshape."""
    logger.info("🚀 Starting robot generation")

    output_dir.mkdir(parents=True, exist_ok=True)

    base_config = load_base_config(base_yaml_path)
    joint_metadata, actuator_metadata, control_frequency = load_metadata(
        metadata_json_path
    )

    config = create_converter_config(
        document_url=document_url,
        output_dir=output_dir,
        base_config=base_config,
        joint_metadata=joint_metadata,
        actuator_metadata=actuator_metadata,
        control_frequency=control_frequency,
        no_cache=no_cache,
    )

    # 1) Download URDF from Onshape
    logger.info("📥 Downloading URDF from Onshape")
    document_info = await download(
        document_url=config.document_url,
        output_dir=config.output_dir,
        config=config,
    )

    # 2) Post-process + add MJCF
    logger.info("🔄 Converting URDF to MJCF")
    urdf_path = document_info.urdf_info.urdf_path
    config.urdf_path = str(urdf_path)

    await postprocess(
        urdf_path=urdf_path,
        config=config,
    )

    mjcf_path = urdf_path.with_suffix(".mjcf")

    logger.info("✅ Robot generation complete!")
    logger.info(f"📄 URDF: {urdf_path}")
    logger.info(f"📄 MJCF: {mjcf_path}")
    logger.info(f"📁 Meshes: {urdf_path.parent / 'meshes'}")


def main() -> None:
    """Main entry point."""
    colorlogging.configure(level=logging.INFO)

    parser = argparse.ArgumentParser(
        description="Generate robot URDF and MJCF from Onshape document",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("document_url", help="The URL of the Onshape document")
    parser.add_argument(
        "-n",
        "--no-cache",
        action="store_true",
        help="Disable caching (forces fresh download from Onshape)",
    )

    args = parser.parse_args()

    try:
        asyncio.run(
            generate_robot(
                document_url=args.document_url,
                no_cache=args.no_cache,
            )
        )
    except Exception as e:
        logger.error(f"❌ Robot generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
