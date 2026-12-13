"""The error type for problems the user can fix."""


class ToolError(Exception):
    """A problem with the input files or the config. The CLI exits with code 2."""
