from django.contrib import admin
from .models import BlogCategory, BlogSubCategory, Blog, BlogImage, BlogComment


class BlogSubCategoryInline(admin.TabularInline):
    model = BlogSubCategory
    extra = 1


class BlogImageInline(admin.TabularInline):
    model = BlogImage
    extra = 1


class BlogCommentInline(admin.TabularInline):
    model = BlogComment
    extra = 0
    readonly_fields = ['user', 'content', 'created_at']


@admin.register(BlogCategory)
class BlogCategoryAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']
    inlines = [BlogSubCategoryInline]


@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'category', 'status', 'views', 'created_at']
    list_filter = ['status', 'category', 'created_at']
    search_fields = ['title', 'content', 'tags']
    readonly_fields = ['views', 'created_at', 'updated_at']
    inlines = [BlogImageInline, BlogCommentInline]


@admin.register(BlogComment)
class BlogCommentAdmin(admin.ModelAdmin):
    list_display = ['user', 'blog', 'created_at']
    search_fields = ['user__username', 'blog__title', 'content']
    readonly_fields = ['created_at']
