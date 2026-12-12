from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now

from core.constants import POSTS_BY_PAGE

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post, User


def selected_posts(posts):
    return posts.select_related('author', 'category', 'location')


def filtered_select_posts(posts, viewer=None):
    published = Q(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    )
    if viewer is not None and viewer.is_authenticated:
        published |= Q(author=viewer)
    return selected_posts(posts).filter(published)


def paginate_posts(request, posts):
    posts = posts.order_by('-pub_date', '-id').prefetch_related('comments')
    paginator = Paginator(posts, POSTS_BY_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))
    for post in page_obj:
        post.comment_count = post.comments.count()
    return page_obj


def index(request):
    posts = filtered_select_posts(Post.objects)
    return render(request, 'blog/index.html', {
        'page_obj': paginate_posts(request, posts),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = filtered_select_posts(category.posts)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': paginate_posts(request, posts),
    })


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    if request.user == profile_user:
        posts = selected_posts(profile_user.posts)
    else:
        posts = filtered_select_posts(profile_user.posts)
    return render(request, 'blog/profile.html', {
        'profile': profile_user,
        'page_obj': paginate_posts(request, posts),
    })


@login_required
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )
    if form.is_valid():
        profile_user = form.save()
        return redirect('blog:profile', username=profile_user.username)
    return render(request, 'blog/user.html', {'form': form})


def get_visible_post(request, post_id):
    return get_object_or_404(
        filtered_select_posts(Post.objects, viewer=request.user),
        pk=post_id,
    )


def render_post_detail(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, post_id):
    post = get_visible_post(request, post_id)
    return render_post_detail(request, post, CommentForm())


@login_required
def create_or_edit_post(request, post_id=None):
    post = None
    if post_id is not None:
        post = get_object_or_404(Post, pk=post_id)
        if post.author_id != request.user.id:
            return redirect('blog:post_detail', post_id=post_id)
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        files=request.FILES if request.method == 'POST' else None,
        instance=post,
    )
    if form.is_valid():
        if post is None:
            form.instance.author = request.user
        form.save()
        if post is not None:
            return redirect('blog:post_detail', post_id=post_id)
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.id:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    return render(
        request, 'blog/create.html', {'form': PostForm(instance=post)}
    )


@login_required
def add_comment(request, post_id):
    post = get_visible_post(request, post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if not form.is_valid():
            return render_post_detail(request, post, form)
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', post_id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    post = get_visible_post(request, post_id)
    comment = get_object_or_404(Comment, post=post, pk=comment_id)
    if comment.author_id != request.user.id:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(
        request.POST if request.method == 'POST' else None,
        instance=comment,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    post = get_visible_post(request, post_id)
    comment = get_object_or_404(Comment, post=post, pk=comment_id)
    if comment.author_id != request.user.id:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
