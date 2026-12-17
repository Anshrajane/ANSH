"""MFTECmd-compatible CSV header specifications and templates."""

MFT_TEMPLATE_COLUMNS = [
    "EntryNumber",
    "SequenceNumber",
    "InUse",
    "ParentEntryNumber",
    "ParentSequenceNumber",
    "ParentPath",
    "FileName",
    "Extension",
    "FileSize",
    "IsDirectory",
    "Created0x10",
    "Created0x30",
    "LastModified0x10",
    "LastModified0x30",
    "LastRecordChange0x10",
    "LastRecordChange0x30",
    "LastAccess0x10",
    "LastAccess0x30",
    "Timestomped",
]

USN_TEMPLATE_COLUMNS = [
    "Name",
    "Extension",
    "EntryNumber",
    "SequenceNumber",
    "ParentEntryNumber",
    "ParentSequenceNumber",
    "ParentPath",
    "UpdateSequenceNumber",
    "UpdateTimestamp",
    "UpdateReasons",
    "FileAttributes",
]

MFT_TEMPLATE_CSV = (
    ",".join(MFT_TEMPLATE_COLUMNS)
    + "\n"
    + "1042,3,True,500,1,.\\Users\\Analyst\\Downloads,quarterly_report.pdf,.pdf,245760,False,"
    + "2026-03-10 09:15:02.1234567,2026-03-10 09:15:02.1234567,"
    + "2026-03-10 09:15:04.4501200,2026-03-10 09:15:04.4501200,"
    + "2026-03-10 09:15:04.4501200,2026-03-10 09:15:04.4501200,"
    + "2026-03-10 09:20:00.0000000,2026-03-10 09:15:02.1234567,False\n"
)

USN_TEMPLATE_CSV = (
    ",".join(USN_TEMPLATE_COLUMNS)
    + "\n"
    + "quarterly_report.pdf,.pdf,1042,3,500,1,.\\Users\\Analyst\\Downloads,8841200,"
    + "2026-03-10 09:15:02.1234567,FileCreate|DataExtend|Close,Archive\n"
)
