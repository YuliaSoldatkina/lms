from django.contrib.auth.models import User, Group
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from unittest.mock import patch
from .models import Course, Lesson, Subscription, Payment

class LessonTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Группа модераторов
        self.moderator_group, _ = Group.objects.get_or_create(name='Модераторы')

        # Обычный пользователь
        self.user = User.objects.create_user(
            username='student', password='testpass123'
        )
        # Модератор
        self.moderator = User.objects.create_user(
            username='moderator', password='testpass123'
        )
        self.moderator.groups.add(self.moderator_group)

        # Курс и урок
        self.course = Course.objects.create(title='Test Course', owner=self.user)
        self.lesson = Lesson.objects.create(
            title='Test Lesson',
            course=self.course,
            owner=self.user,
            video_link='https://youtube.com/watch?v=test'
        )

    # ---------- CRUD уроков ----------

    def test_lesson_list(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/lessons/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_lesson_retrieve(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(f'/api/lessons/{self.lesson.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Test Lesson')

    def test_lesson_create(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'title': 'New Lesson',
            'course': self.course.id,
            'video_link': 'https://youtube.com/watch?v=new'
        }
        response = self.client.post('/api/lessons/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Lesson.objects.filter(title='New Lesson').exists())

    def test_lesson_update(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'title': 'Updated Lesson',
            'course': self.course.id,
            'video_link': 'https://youtube.com/watch?v=updated'
        }
        response = self.client.put(f'/api/lessons/{self.lesson.id}/', data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, 'Updated Lesson')

    def test_lesson_delete(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.delete(f'/api/lessons/{self.lesson.id}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Lesson.objects.filter(id=self.lesson.id).exists())

    # ---------- Валидатор ссылок ----------

    def test_lesson_create_invalid_url(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'title': 'Bad Lesson',
            'course': self.course.id,
            'video_link': 'https://skillbox.ru/course'
        }
        response = self.client.post('/api/lessons/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('video_link', response.data)

    # ---------- Права доступа ----------

    def test_lesson_create_anonymous(self):
        # Аноним не может создать урок
        response = self.client.post('/api/lessons/', {
            'title': 'Anon Lesson',
            'course': self.course.id
        })
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_lesson_create_by_moderator(self):
        # Модератор не может создавать уроки
        self.client.force_authenticate(user=self.moderator)
        response = self.client.post('/api/lessons/', {
            'title': 'Mod Lesson',
            'course': self.course.id
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ---------- Подписка ----------

    def test_subscribe(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post('/api/subscriptions/', {'course_id': self.course.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], 'подписка добавлена')
        self.assertTrue(Subscription.objects.filter(
            user=self.user, course=self.course
        ).exists())

    def test_unsubscribe(self):
        Subscription.objects.create(user=self.user, course=self.course)
        self.client.force_authenticate(user=self.user)
        response = self.client.post('/api/subscriptions/', {'course_id': self.course.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], 'подписка удалена')
        self.assertFalse(Subscription.objects.filter(
            user=self.user, course=self.course
        ).exists())

    def test_subscription_anonymous(self):
        response = self.client.post('/api/subscriptions/', {'course_id': self.course.id})
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_course_is_subscribed_field(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(f'/api/courses/{self.course.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('is_subscribed', response.data)
        self.assertFalse(response.data['is_subscribed'])

        # Подпишемся и проверим снова
        Subscription.objects.create(user=self.user, course=self.course)
        response = self.client.get(f'/api/courses/{self.course.id}/')
        self.assertTrue(response.data['is_subscribed'])

    # ---------- Пагинация ----------

    def test_lesson_pagination(self):
        # Создадим ещё 12 уроков, чтобы было больше одной страницы
        for i in range(12):
            Lesson.objects.create(
                title=f'Lesson {i}',
                course=self.course,
                owner=self.user,
                video_link='https://youtube.com/watch?v=test'
            )
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/lessons/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # По умолчанию page_size=10
        self.assertEqual(len(response.data['results']), 10)
        self.assertEqual(response.data['count'], 13)  # 1 старый + 12 новых

    def test_lesson_pagination_page_size_param(self):
        for i in range(12):
            Lesson.objects.create(
                title=f'Lesson {i}',
                course=self.course,
                owner=self.user,
                video_link='https://youtube.com/watch?v=test'
            )
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/lessons/?page_size=5')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 5)


from unittest.mock import patch


class PaymentTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='payer', password='testpass123'
        )
        self.course = Course.objects.create(title='Paid Course', owner=self.user)

    @patch('lms.services.stripe.Product.create')
    @patch('lms.services.stripe.Price.create')
    @patch('lms.services.stripe.checkout.Session.create')
    def test_create_payment(self, mock_session, mock_price, mock_product):
        # Настраиваем, что вернут замоканные вызовы Stripe
        mock_product.return_value = {'id': 'prod_test_123'}
        mock_price.return_value = {'id': 'price_test_123'}
        mock_session.return_value = {
            'id': 'cs_test_123',
            'url': 'https://checkout.stripe.com/pay/cs_test_123',
        }

        self.client.force_authenticate(user=self.user)
        response = self.client.post('/api/payments/', {'course_id': self.course.id})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['stripe_session_id'], 'cs_test_123')
        self.assertEqual(response.data['payment_link'], 'https://checkout.stripe.com/pay/cs_test_123')

        # Проверяем, что платёж сохранён в базе
        payment = Payment.objects.first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.user, self.user)
        self.assertEqual(payment.course, self.course)
        self.assertEqual(payment.stripe_session_id, 'cs_test_123')
        self.assertEqual(payment.status, 'pending')

        # Проверяем, что Stripe вызван с правильными аргументами
        mock_product.assert_called_once()
        mock_price.assert_called_once()
        mock_session.assert_called_once()

    @patch('lms.services.stripe.Product.create')
    @patch('lms.services.stripe.Price.create')
    @patch('lms.services.stripe.checkout.Session.create')
    def test_create_payment_price_in_kopecks(self, mock_session, mock_price, mock_product):
        mock_product.return_value = {'id': 'prod_test_123'}
        mock_price.return_value = {'id': 'price_test_123'}
        mock_session.return_value = {
            'id': 'cs_test_123',
            'url': 'https://checkout.stripe.com/pay/cs_test_123',
        }

        self.client.force_authenticate(user=self.user)
        self.client.post('/api/payments/', {'course_id': self.course.id})

        # Проверяем, что цена передана в копейках (1000 * 100 = 100000)
        call_kwargs = mock_price.call_args.kwargs
        self.assertEqual(call_kwargs['unit_amount'], 100000)

    def test_create_payment_anonymous(self):
        response = self.client.post('/api/payments/', {'course_id': self.course.id})
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_create_payment_course_not_found(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post('/api/payments/', {'course_id': 99999})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


from django.utils import timezone
from datetime import timedelta
from .tasks import send_course_update_email, deactivate_inactive_users


class CeleryTasksTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='subscriber', password='testpass123', email='sub@example.com'
        )
        self.course = Course.objects.create(title='Test Course', owner=self.user)
        Subscription.objects.create(user=self.user, course=self.course)

    def test_send_course_update_email(self):
        # Вызываем задачу напрямую (без .delay), чтобы проверить логику
        result = send_course_update_email(self.course.id)
        self.assertIn('Письма отправлены', result)

    def test_send_course_update_email_no_subscribers(self):
        # Курс без подписчиков
        other_course = Course.objects.create(title='No Subs', owner=self.user)
        result = send_course_update_email(other_course.id)
        self.assertEqual(result, 'Нет подписчиков')

    def test_send_course_update_email_course_not_found(self):
        result = send_course_update_email(99999)
        self.assertIn('не найден', result)

    def test_deactivate_inactive_users(self):
        # Пользователь, который не заходил 40 дней
        inactive_user = User.objects.create_user(
            username='inactive', password='testpass123'
        )
        inactive_user.last_login = timezone.now() - timedelta(days=40)
        inactive_user.save()

        # Пользователь, который заходил вчера
        active_user = User.objects.create_user(
            username='active', password='testpass123'
        )
        active_user.last_login = timezone.now() - timedelta(days=1)
        active_user.save()

        result = deactivate_inactive_users()

        inactive_user.refresh_from_db()
        active_user.refresh_from_db()

        self.assertFalse(inactive_user.is_active)
        self.assertTrue(active_user.is_active)
        self.assertIn('Заблокировано', result)