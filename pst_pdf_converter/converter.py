from __future__ import annotations

import dataclasses
import datetime as dt
import os
from pathlib import Path
from typing import Iterable, Optional

try:
    import pypff  # type: ignore
except ImportError:  # pragma: no cover - runtime check handled by UI
    pypff = None

try:
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas
except ImportError:  # pragma: no cover - runtime check handled by UI
    canvas = None
    LETTER = (612.0, 792.0)
    inch = 72.0


@dataclasses.dataclass
class ConversionOptions:
    pst_path: Path
    output_dir: Path
    split_by_folder: bool
    max_messages_per_pdf: int
    include_attachment_list: bool


@dataclasses.dataclass
class ConversionProgress:
    current_folder: str
    processed_messages: int
    total_messages: int


class ConversionError(RuntimeError):
    pass


def _format_datetime(value: Optional[dt.datetime]) -> str:
    if not value:
        return "Unknown"
    return value.strftime("%Y-%m-%d %H:%M")


def _safe_filename(value: str) -> str:
    cleaned = "".join(char for char in value if char.isalnum() or char in " _-()").strip()
    return cleaned or "folder"


def _iter_folders(root_folder) -> Iterable:
    yield root_folder
    for index in range(root_folder.get_number_of_sub_folders()):
        sub_folder = root_folder.get_sub_folder(index)
        yield from _iter_folders(sub_folder)


def _count_messages(folder) -> int:
    total = folder.get_number_of_messages()
    for index in range(folder.get_number_of_sub_folders()):
        total += _count_messages(folder.get_sub_folder(index))
    return total


def _message_to_text(message, include_attachment_list: bool) -> list[str]:
    lines = [
        f"Subject: {message.subject or 'No subject'}",
        f"Sender: {message.sender_name or 'Unknown'}",
        f"Sent: {_format_datetime(message.client_submit_time)}",
        f"To: {message.display_to or 'Unknown'}",
    ]

    if include_attachment_list:
        attachment_count = message.get_number_of_attachments()
        if attachment_count:
            lines.append("Attachments:")
            for index in range(attachment_count):
                attachment = message.get_attachment(index)
                filename = attachment.get_filename()
                lines.append(f"  - {filename or 'Unnamed attachment'}")
        else:
            lines.append("Attachments: None")

    lines.append("")
    body = message.plain_text_body or message.html_body or ""
    lines.extend(body.splitlines() or ["(No body)"])
    return lines


def _write_pdf(
    output_path: Path,
    messages: Iterable,
    include_attachment_list: bool,
    title: str,
) -> None:
    if canvas is None:
        raise ConversionError("reportlab is required to create PDF files.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_canvas = canvas.Canvas(str(output_path), pagesize=LETTER)
    pdf_canvas.setTitle(title)
    width, height = LETTER
    margin = inch * 0.75
    line_height = 12

    for message in messages:
        text_object = pdf_canvas.beginText()
        text_object.setTextOrigin(margin, height - margin)
        text_object.setLeading(line_height)
        text_object.setFont("Helvetica", 10)

        for line in _message_to_text(message, include_attachment_list):
            if text_object.getY() < margin:
                pdf_canvas.drawText(text_object)
                pdf_canvas.showPage()
                text_object = pdf_canvas.beginText()
                text_object.setTextOrigin(margin, height - margin)
                text_object.setLeading(line_height)
                text_object.setFont("Helvetica", 10)
            text_object.textLine(line)

        pdf_canvas.drawText(text_object)
        pdf_canvas.showPage()

    pdf_canvas.save()


def convert_pst(
    options: ConversionOptions,
    progress_callback=None,
) -> None:
    if pypff is None:
        raise ConversionError("pypff is required to read PST files.")

    if canvas is None:
        raise ConversionError("reportlab is required to create PDF files.")

    pst_file = pypff.file()
    pst_file.open(str(options.pst_path))

    try:
        root_folder = pst_file.get_root_folder()
        total_messages = _count_messages(root_folder)
        processed_messages = 0

        if options.split_by_folder:
            for folder in _iter_folders(root_folder):
                folder_name = _safe_filename(folder.name or "Root")
                output_base = options.output_dir / folder_name
                messages = [folder.get_message(i) for i in range(folder.get_number_of_messages())]
                if not messages:
                    continue

                for chunk_index in range(0, len(messages), options.max_messages_per_pdf):
                    chunk = messages[chunk_index : chunk_index + options.max_messages_per_pdf]
                    suffix = chunk_index // options.max_messages_per_pdf + 1
                    output_path = output_base / f"{folder_name}-{suffix}.pdf"
                    _write_pdf(
                        output_path,
                        chunk,
                        options.include_attachment_list,
                        title=f"{folder_name} ({suffix})",
                    )
                    processed_messages += len(chunk)
                    if progress_callback:
                        progress_callback(
                            ConversionProgress(
                                current_folder=folder.name or "Root",
                                processed_messages=processed_messages,
                                total_messages=total_messages,
                            )
                        )
        else:
            all_messages = []
            for folder in _iter_folders(root_folder):
                for index in range(folder.get_number_of_messages()):
                    all_messages.append(folder.get_message(index))

            if not all_messages:
                raise ConversionError("No messages were found in the PST file.")

            for chunk_index in range(0, len(all_messages), options.max_messages_per_pdf):
                chunk = all_messages[chunk_index : chunk_index + options.max_messages_per_pdf]
                suffix = chunk_index // options.max_messages_per_pdf + 1
                output_path = options.output_dir / f"pst-export-{suffix}.pdf"
                _write_pdf(
                    output_path,
                    chunk,
                    options.include_attachment_list,
                    title=f"PST Export ({suffix})",
                )
                processed_messages += len(chunk)
                if progress_callback:
                    progress_callback(
                        ConversionProgress(
                            current_folder="All folders",
                            processed_messages=processed_messages,
                            total_messages=total_messages,
                        )
                    )
    finally:
        pst_file.close()

    if processed_messages == 0:
        raise ConversionError("No messages were converted. Check the PST file contents.")

    if progress_callback:
        progress_callback(
            ConversionProgress(
                current_folder="Done",
                processed_messages=processed_messages,
                total_messages=total_messages,
            )
        )
