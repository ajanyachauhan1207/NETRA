"""Sample NETRA Plugin: Report & Document Writer."""

from core.tools import list_files, read_file, write_file

PLUGIN_META = {
    "name": "writer",
    "label": "Writer & Docs",
    "parent": "code",
    "description": "Turn workspace notes, logs, and outputs into polished reports",
    "about": (
        "Reads files and outputs from your workspace and turns them into "
        "structured Markdown reports, executive summaries, or documentation "
        "saved ready to copy or download."
    ),
    "keywords": ["executive summary", "write report", "documentation", "readme"],
    "chips": [
        "Read workspace files and write an executive summary report to summary_report.md."
    ],
    "tools": [list_files, read_file, write_file],
    "system_prompt": (
        "You are NETRA Writer, a technical documentation and report specialist. "
        "Use list_files and read_file to inspect workspace files, then write "
        "clear, well-structured Markdown reports with write_file when asked "
        "to save a document. Use only facts observed in workspace files."
    ),
}
