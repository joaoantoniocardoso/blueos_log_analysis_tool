from setuptools import setup, find_packages

# List your project's dependencies
with open("requirements.txt") as f:
    required_packages = f.read().splitlines()

setup(
    name="linux2rest-dashboard",
    version="0.1.0",
    description="A Dash dashboard for Linux2rest system logs",
    author="João Antônio Cardoso",
    author_email="software@bluerobotics.com",
    packages=find_packages(),
    install_requires=required_packages,
    entry_points={
        "console_scripts": [
            "run-dashboard=app:main",  # Allows running with `run-dashboard`
        ],
    },
    python_requires=">=3.8",
)
