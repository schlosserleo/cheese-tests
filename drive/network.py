"""Turns the network of the app off and on again with a command of its own."""
import shlex
import subprocess


class Network:
    def __init__(self, command):
        self.command = shlex.split(command)

    def off(self):
        subprocess.run([*self.command, "off"], check=True, timeout=60)

    def on(self):
        subprocess.run([*self.command, "on"], check=True, timeout=60)
