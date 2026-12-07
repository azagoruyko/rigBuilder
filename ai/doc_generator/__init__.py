import os

from ..engine import AiError

MAX_DOC_CHUNK_CHARS = 48_000

PROMPT_FILE = os.path.join(os.path.dirname(__file__), 'prompt.md')

with open(PROMPT_FILE, 'r', encoding='utf-8') as f:
    PROMPT_TEMPLATE = f.read()


def getChunks(text: str, maxChars: int = None):
    """
    Splits input text/code into logical chunks based on block structure and max limit.
    """
    if maxChars is None:
        maxChars = MAX_DOC_CHUNK_CHARS

    lines = text.splitlines()
    chunks = []
    currentChunkLines = []
    currentLen = 0

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()

        if not stripped or stripped.startswith('#'):
            currentChunkLines.append(line)
            currentLen += len(line) + 1
            i += 1
            continue

        indent = len(line) - len(stripped)
        keywords = ('def ', 'class ', 'if ', 'for ', 'while ', 'try ', 'with ', 'elif ', 'else:', 'except ')
        isBlockStart = any(stripped.startswith(k) for k in keywords)

        if isBlockStart:
            blockLines = [line]
            j = i + 1
            while j < len(lines):
                nextStripped = lines[j].lstrip()
                if not nextStripped or nextStripped.startswith('#'):
                    blockLines.append(lines[j])
                    j += 1
                    continue

                nextIndent = len(lines[j]) - len(nextStripped)
                if nextIndent > indent:
                    blockLines.append(lines[j])
                    j += 1
                else:
                    break

            blockText = "\n".join(blockLines)
            blockLen = len(blockText)

            if currentLen + blockLen > maxChars and currentChunkLines:
                chunks.append("\n".join(currentChunkLines).strip())
                currentChunkLines = blockLines
                currentLen = blockLen
            else:
                currentChunkLines.extend(blockLines)
                currentLen += blockLen + 1
            i = j
        else:
            if currentLen + len(line) > maxChars and currentChunkLines:
                chunks.append("\n".join(currentChunkLines).strip())
                currentChunkLines = [line]
                currentLen = len(line)
            else:
                currentChunkLines.append(line)
                currentLen += len(line) + 1
            i += 1

    if currentChunkLines:
        t = "\n".join(currentChunkLines).strip()
        if t:
            chunks.append(t)

    return chunks


def stripCodeBlocks(text: str) -> str:
    """Strips outer markdown code block delimiters if present."""
    if not text:
        return text
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def run(inputText: str, complete) -> str:
    """Generate documentation, summarizing source in chunks when needed."""
    chunks = getChunks(inputText)
    chunks = [chunk[offset:offset + MAX_DOC_CHUNK_CHARS]
              for chunk in chunks for offset in range(0, len(chunk), MAX_DOC_CHUNK_CHARS)]

    if not chunks:
        raise AiError("There is no module content to document.")

    if len(chunks) == 1:
        source = chunks[0]
    else:
        chunkSummaries = []
        for index, chunk in enumerate(chunks, 1):
            summary = complete(
                "Describe the functional purpose, inputs, and outputs of this portion of the module.",
                chunk,
            )
            chunkSummaries.append(f"### Chunk {index} Summary\n{summary}")

        source = "\n\n".join(chunkSummaries)

    doc = stripCodeBlocks(complete(PROMPT_TEMPLATE.strip(), source))
    if not doc:
        raise AiError("The model returned empty documentation.")

    return doc
