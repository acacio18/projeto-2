from rest_framework.pagination import PageNumberPagination


class Paginacao(PageNumberPagination):
    page_size = 50
    max_page_size = 200
    page_query_param = "pagina"
    page_size_query_param = "por_pagina"
    page_query_description = "Número da página."
    page_size_query_description = "Itens por página (até 200; padrão 50)."

    def get_paginated_response_schema(self, schema):
        """Na primeira e na última página, um dos endereços é nulo (o DRF escreve isso à moda do 3.0)."""
        resposta = super().get_paginated_response_schema(schema)
        for vizinha in ("next", "previous"):
            resposta["properties"][vizinha] |= {"type": ["string", "null"]}
            resposta["properties"][vizinha].pop("nullable")
        return resposta
