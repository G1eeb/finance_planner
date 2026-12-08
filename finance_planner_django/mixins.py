class DataMixin:
    """Общие заголовки, контекст и размер страницы для CBV."""

    title_page = None
    paginate_by = 5
    extra_context = None

    def get_mixin_context(self, **kwargs):
        context = {"title": self.title_page}
        context.update(kwargs)
        return context

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return {**self.get_mixin_context(), **context}
