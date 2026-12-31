# Importing required modules
import os
from dotenv import load_dotenv
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_DIR = BASE_DIR / ".config"
ENV_FILE = CONFIG_DIR / ".env"

# Load local environment configuration
load_dotenv(dotenv_path=ENV_FILE, override=False)

# Application configuration
FASTUI_MODE = os.getenv("FASTUI_MODE", "demo")
FASTUI_SCENARIO = os.getenv("FASTUI_SCENARIO", "infrastructure")

# AWS configuration
AWS_PROFILE = os.getenv("AWS_PROFILE")
AWS_REGION = os.getenv("AWS_REGION")

# Kubernetes configuration
EKS_CLUSTER = os.getenv("EKS_CLUSTER")
KUBECONFIG = os.getenv("KUBECONFIG")
KUBE_CONTEXT = os.getenv("KUBE_CONTEXT")
KUBE_NAMESPACE = os.getenv("KUBE_NAMESPACE")

# Supported application settings
SUPPORTED_MODES = {"demo", "live"}
SUPPORTED_SCENARIOS = {"configuration", "infrastructure"}

# Validate application mode
if FASTUI_MODE not in SUPPORTED_MODES:
    raise ValueError(f"Unsupported FASTUI_MODE: {FASTUI_MODE}")


# Validate demonstration scenario
if FASTUI_SCENARIO not in SUPPORTED_SCENARIOS:
    raise ValueError(f"Unsupported FASTUI_SCENARIO: {FASTUI_SCENARIO}")


# Validate live configuration
if FASTUI_MODE == "live":
    if FASTUI_SCENARIO != "infrastructure":
        raise ValueError("Live mode only supports the infrastructure scenario")

    required_settings = {
        "AWS_PROFILE": AWS_PROFILE,
        "AWS_REGION": AWS_REGION,
        "EKS_CLUSTER": EKS_CLUSTER,
        "KUBECONFIG": KUBECONFIG,
        "KUBE_CONTEXT": KUBE_CONTEXT,
        "KUBE_NAMESPACE": KUBE_NAMESPACE,
    }

    missing_settings = [name for name, value in required_settings.items() if not value]

    if missing_settings:
        raise ValueError(f"Missing required configuration: {', '.join(missing_settings)}")


if __name__ == "__main__":
    print(f"Configuration file found: {ENV_FILE.is_file()}")
    print(f"Application mode: {FASTUI_MODE}")
    print(f"Scenario: {FASTUI_SCENARIO}")
    print("Configuration validation successful.")
