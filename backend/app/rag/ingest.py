"""
The chunking pipeline that turned raw scripts/outlines into rag_chunks.json
(module/topic-level chunking, not blind splitting; Arabic-stripped and
gibberish-cleaned; 90 courses, 571 chunks).
STATUS: DONE for the 90 verified courses. Re-run this if/when the college
supplies real documents for the remaining ~60 estimated-only courses.
The actual chunking logic lives in the project history with Claude --
ask for it again if rebuilding.
"""
