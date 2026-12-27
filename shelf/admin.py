from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    User,
    Book,
    Edition,
    Variant,
    Shelf,
    Comment,
    Follow,
    Notice,
    Report,
    Collection,
)

admin.site.register(User, UserAdmin)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "kind", "status", "views"]
    list_filter = ["kind", "status"]
    search_fields = ["title", "author__username"]
    readonly_fields = ["chapters", "version", "language", "original"]


admin.site.register(
    [Edition, Variant, Shelf, Comment, Follow, Notice, Report, Collection]
)

from .models import Voice, NarrationPreset


@admin.register(Voice, NarrationPreset)
class CatalogAdmin(admin.ModelAdmin):
    list_display = ["name", "enabled"]
    list_editable = ["enabled"]
