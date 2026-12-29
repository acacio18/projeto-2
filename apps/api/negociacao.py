from rest_framework.negotiation import BaseContentNegotiation


class SempreJson(BaseContentNegotiation):
    """Responde JSON seja qual for o ``Accept``: quem pede um PDF recebe o arquivo pronto, sem erro 406."""

    def select_parser(self, request, parsers):
        return next((p for p in parsers if request.content_type.startswith(p.media_type)), None)

    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type
