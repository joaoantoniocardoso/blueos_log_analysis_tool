# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy the current directory contents into the container at /app
# This includes setup.py, requirements.txt, and your source code
COPY . /app

# Install any needed packages specified in requirements.txt
# and install the project in editable mode
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install -e .

# Make port 8050 available to the world outside this container
EXPOSE 8050

# Run app.py when the container launches
# Assumes your main function is the entry point via setup.py console script
CMD ["run-dashboard", "--logdir", "/data"]