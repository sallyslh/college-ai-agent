"""
Turns a piece of text into an embedding (a list of numbers representing
its meaning), using the same OpenAI model the 571 course_chunks were
originally embedded with (text-embedding-3-small) -- so a search query and
the stored chunks are comparable.

The chunk-embedding step itself already happened once, by hand, using
_generate_embeddings_reference.py -- this file is only for embedding new
text at request time (e.g. a student's question), not for re-embedding
the whole course catalog.
"""

from openai import OpenAI

from app.config import settings

_client = OpenAI(api_key=settings.openai_api_key)

EMBEDDING_MODEL = "text-embedding-3-small"


def get_embedding(text: str) -> list[float]:
    response = _client.embeddings.create(model=EMBEDDING_MODEL, input=text)
    return response.data[0].embedding
