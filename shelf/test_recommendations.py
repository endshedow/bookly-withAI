from django.test import TestCase
from rest_framework.test import APIClient
from .models import User, Book, Shelf


class PersonalFeedTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('reader', password='test-pass')
        self.other = User.objects.create_user('other', password='test-pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.story = Book.objects.create(author=self.other, title='Reading', genre='Фантастика', status='published', chapters=[{'id':'a'}, {'id':'b'}])
        self.related = Book.objects.create(author=self.other, title='Next', genre='Фантастика', status='published', views=2)
        self.popular = Book.objects.create(author=self.other, title='Popular', genre='История', status='published', views=100)

    def first(self):
        response=self.client.get('/api/v1/feed/?tab=personal')
        self.assertEqual(response.status_code,200)
        return response.json()['results'][0]['id']

    def test_reading_without_likes_updates_recommendations(self):
        self.assertEqual(self.first(),str(self.popular.pk))
        response=self.client.put(f'/api/v1/books/{self.story.pk}/state/', {'progress':{'chapter':'b','within':0}},format='json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.first(),str(self.related.pk))

    def test_listening_counts_but_opening_page_does_not(self):
        row=Shelf.objects.create(user=self.user,book=self.story,progress={'chapter':'a','within':0},listening={'time':0,'index':0})
        self.assertEqual(self.first(),str(self.popular.pk))
        row.listening={'time':45,'index':0};row.save()
        self.assertEqual(self.first(),str(self.related.pk))

    def test_hidden_low_rated_and_other_users_do_not_teach_interests(self):
        Shelf.objects.create(user=self.other,book=self.story,favorite=True)
        self.assertEqual(self.first(),str(self.popular.pk))
        row=Shelf.objects.create(user=self.user,book=self.story,favorite=True,hidden=True)
        self.assertEqual(self.first(),str(self.popular.pk))
        row.hidden=False;row.rating=1;row.save()
        self.assertEqual(self.first(),str(self.popular.pk))

    def test_finished_books_and_opt_out(self):
        Shelf.objects.create(user=self.user,book=self.story,completed_once=True)
        self.assertEqual(self.first(),str(self.related.pk))
        response=self.client.patch('/api/v1/auth/me/',{'preferences':{'personal':False}},format='json')
        self.assertEqual(response.status_code,200)
        before=self.first()
        Shelf.objects.filter(user=self.user).update(favorite=True,liked=True)
        self.assertEqual(self.first(),before)

    def test_more_liked_genre_outweighs_popularity(self):
        Shelf.objects.create(user=self.user,book=self.story,favorite=True)
        Shelf.objects.create(user=self.user,book=self.popular,liked=True)
        self.assertEqual(self.first(),str(self.related.pk))
