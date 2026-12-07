"""External integrations: WhatsApp Cloud API, image OCR, speech-to-text.

Integrations never write agreement records. They turn external events into a
NormalisedInput and hand it to the backend through an IngestHandler.
"""
