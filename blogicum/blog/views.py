from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.generic import ListView

from core.constants import POSTS_BY_PAGE

from .forms import CommentForm, PostForm, UserForm
from .models import Category, Comment, Post

User = get_user_model()


def select_related_posts(posts):
    return posts.select_related('author', 'category', 'location')


def published_posts():
    return Post.objects.filter(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    )


def is_post_visible(post):
    return (
        post.is_published
        and post.pub_date <= timezone.now()
        and (post.category is None or post.category.is_published)
    )


def is_post_author(request, post):
    return request.user.is_authenticated and request.user == post.author


def is_comment_author(request, comment):
    return request.user.is_authenticated and request.user == comment.author


class IndexView(ListView):
    template_name = 'blog/index.html'
    paginate_by = POSTS_BY_PAGE

    def get_queryset(self):
        return select_related_posts(published_posts())


class CategoryView(ListView):
    template_name = 'blog/category.html'
    paginate_by = POSTS_BY_PAGE

    def get_queryset(self):
        self.category = get_object_or_404(
            Category, slug=self.kwargs['category_slug'], is_published=True
        )
        return select_related_posts(
            published_posts().filter(category=self.category)
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['category'] = self.category
        return context


class ProfileView(ListView):
    template_name = 'blog/profile.html'
    paginate_by = POSTS_BY_PAGE

    def get_queryset(self):
        self.profile = get_object_or_404(
            User, username=self.kwargs['username']
        )
        posts = Post.objects.filter(author=self.profile)
        if self.request.user != self.profile:
            posts = posts.filter(
                is_published=True,
                pub_date__lte=timezone.now(),
                category__is_published=True,
            )
        return select_related_posts(posts)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['profile'] = self.profile
        return context


def post_detail(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        id=post_id
    )
    if not is_post_visible(post) and not is_post_author(request, post):
        raise Http404
    context = {
        'post': post,
        'comments': post.comments.order_by('created_at'),
        'form': CommentForm(),
    }
    return render(request, 'blog/detail.html', context)


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect(
                reverse('blog:profile', args=[request.user.username])
            )
    else:
        form = PostForm()
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.user != post.author:
        return redirect(reverse('blog:post_detail', args=[post.id]))
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect(reverse('blog:post_detail', args=[post.id]))
    else:
        form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


def delete_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.method == 'POST' and request.user == post.author:
        post.delete()
        return redirect('blog:index')
    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.author = request.user
            comment.post = post
            comment.save()
            return redirect(reverse('blog:post_detail', args=[post.id]))
    return redirect(reverse('blog:post_detail', args=[post.id]))


@login_required
def edit_comment(request, post_id, comment_id):
    post = get_object_or_404(Post, id=post_id)
    comment = get_object_or_404(Comment, id=comment_id, post=post)
    if request.user != comment.author:
        return redirect(reverse('blog:post_detail', args=[post.id]))
    if request.method == 'POST':
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect(reverse('blog:post_detail', args=[post.id]))
    else:
        form = CommentForm(instance=comment)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form
    })


def delete_comment(request, post_id, comment_id):
    post = get_object_or_404(Post, id=post_id)
    comment = get_object_or_404(Comment, id=comment_id, post=post)
    if request.method == 'POST' and is_comment_author(request, comment):
        comment.delete()
        return redirect(reverse('blog:post_detail', args=[post.id]))
    return render(request, 'blog/comment.html', {'comment': comment})


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = UserForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('blog:profile', args=[request.user.username])
            )
    else:
        form = UserForm(instance=request.user)
    return render(request, 'blog/user.html', {'form': form})
