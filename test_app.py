import unittest, os
from app import create_app, db
from models import User, Task, AnalyticsLog, DailyGoalProgress
from datetime import date, timedelta
from config import Config

TEST_DB_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'instance', 'test_notebook.db')

from sqlalchemy.pool import StaticPool

class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{TEST_DB_PATH}"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False}
    }
    WTF_CSRF_ENABLED = False


class NotebookAppTestCase(unittest.TestCase):
    def setUp(self):
        self.app_instance = create_app(TestConfig)
        self.app = self.app_instance.test_client()
        self.app_context = self.app_instance.app_context()
        self.app_context.push()
        db.drop_all()
        db.create_all()

    def tearDown(self):
        db.session.close()
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.app_context.pop()



    def test_signup_login_flow(self):
        # 1. Signup user
        res = self.app.post('/signup', data={
            'username': 'testuser',
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Welcome to your personal productivity notebook', res.data)

        # 2. Test logout
        res_logout = self.app.get('/logout', follow_redirects=True)
        self.assertIn(b'logged out safely', res_logout.data)

        # 3. Test duplicate signup failure (when logged out)
        res2 = self.app.post('/signup', data={
            'username': 'testuser',
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.assertIn(b'Username is already taken', res2.data)


        # 4. Protected route without auth
        res_protected = self.app.get('/dashboard', follow_redirects=True)
        self.assertIn(b'Please log in to access your Eloa notebook', res_protected.data)

        # 5. Login
        res_login = self.app.post('/login', data={
            'username': 'testuser',
            'password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(res_login.status_code, 200)
        self.assertIn(b'Welcome back', res_login.data)

    def test_task_crud_and_measurable_performance(self):
        # Signup & login
        self.app.post('/signup', data={'username': 'taskuser', 'password': 'password123', 'confirm_password': 'password123'})

        # Create quantifiable task (Target: 3 hours, Actual: 2.5 hours -> 83.3%)
        res = self.app.post('/api/tasks', json={
            'title': 'Study Python for 3 hours',
            'category': 'daily',
            'priority': 'high',
            'is_measurable': True,
            'target_value': 3.0,
            'actual_value': 2.5,
            'unit': 'hours',
            'due_date': str(date.today())
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])
        task_id = data['task']['id']
        self.assertEqual(data['task']['performance_percentage'], 83.3)

        # Toggle completion
        res_toggle = self.app.post(
            f'/api/tasks/{task_id}/toggle',
            json={'actual_value': 2.5},
        )
        self.assertEqual(res_toggle.status_code, 200)
        toggle_data = res_toggle.get_json()
        self.assertEqual(toggle_data['task']['status'], 'completed')

        # Check analytics API reflects data
        res_analytics = self.app.get('/api/analytics?period=week')
        self.assertEqual(res_analytics.status_code, 200)
        analytics_data = res_analytics.get_json()
        self.assertGreaterEqual(analytics_data['summary']['total_tasks'], 1)

    def test_daily_task_from_yesterday_is_not_checked_today(self):
        self.app.post('/signup', data={
            'username': 'dailyuser',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        user_id = User.query.filter_by(username='dailyuser').one().id
        task = Task(
            user_id=user_id,
            title='Daily reading',
            category='daily',
            priority='medium',
            status='completed',
        )
        db.session.add(task)
        db.session.flush()
        db.session.add(AnalyticsLog(
            user_id=user_id,
            task_id=task.id,
            log_date=date.today() - timedelta(days=1),
            category='daily',
            performance_percentage=100,
            status='completed',
        ))
        db.session.commit()

        response = self.app.get('/tasks')

        self.assertEqual(response.status_code, 200)
        item = response.data.decode().split(f'data-task-id="{task.id}"', 1)[1].split('</li>', 1)[0]
        self.assertNotIn('checked', item)
        dashboard_before = self.app.get('/dashboard')
        self.assertIn(b'id="today-remaining-count">1', dashboard_before.data)

        marked_today = self.app.post(f'/api/tasks/{task.id}/toggle')
        self.assertEqual(marked_today.get_json()['task']['status'], 'completed')
        self.assertTrue(AnalyticsLog.query.filter_by(
            task_id=task.id,
            log_date=date.today(),
            status='completed',
        ).first())
        dashboard_after = self.app.get('/dashboard')
        self.assertIn(b'id="today-remaining-count">0', dashboard_after.data)

    def test_measurable_completion_requires_and_saves_daily_amount(self):
        self.app.post('/signup', data={
            'username': 'measureuser',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        user_id = User.query.filter_by(username='measureuser').one().id
        task = Task(
            user_id=user_id,
            title='Read pages',
            category='daily',
            priority='medium',
            status='pending',
            is_measurable=True,
            target_value=10,
            unit='pages',
        )
        db.session.add(task)
        db.session.commit()

        missing_amount = self.app.post(f'/api/tasks/{task.id}/toggle')
        self.assertEqual(missing_amount.status_code, 400)
        self.assertIn('valid amount', missing_amount.get_json()['error'])

        saved = self.app.post(
            f'/api/tasks/{task.id}/toggle',
            json={'actual_value': '2.5'},
        )
        self.assertEqual(saved.status_code, 200)
        progress = DailyGoalProgress.query.filter_by(
            task_id=task.id,
            log_date=date.today(),
        ).one()
        self.assertEqual(float(progress.actual_value), 2.5)
        self.assertEqual(float(progress.completion_percentage), 25)

    def test_partial_daily_progress_is_visible_in_analytics_with_precision(self):
        self.app.post('/signup', data={
            'username': 'stepsuser',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        user_id = User.query.filter_by(username='stepsuser').one().id
        task = Task(
            user_id=user_id,
            title='Walk 10,000 steps',
            category='daily',
            priority='medium',
            status='pending',
            is_measurable=True,
            target_value=10000,
            unit='steps',
        )
        db.session.add(task)
        db.session.commit()

        first_progress = self.app.post(
            f'/api/tasks/{task.id}/toggle',
            json={'actual_value': '2000'},
        )
        self.assertEqual(first_progress.status_code, 200)
        self.assertEqual(first_progress.get_json()['task']['performance_percentage'], 20.0)

        analytics = self.app.get('/api/analytics?period=today').get_json()
        self.assertEqual(analytics['summary']['avg_performance'], 20.0)
        self.assertEqual(analytics['line_chart']['daily_performance'][-1], 20.0)
        self.assertEqual(analytics['category_stats']['daily']['avg_performance'], 20.0)

        self.app.post(f'/api/tasks/{task.id}/toggle')
        small_progress = self.app.post(
            f'/api/tasks/{task.id}/toggle',
            json={'actual_value': '0.5'},
        )
        self.assertEqual(small_progress.status_code, 200)
        self.assertEqual(small_progress.get_json()['task']['performance_percentage'], 0.005)

        analytics = self.app.get('/api/analytics?period=today').get_json()
        self.assertEqual(analytics['summary']['avg_performance'], 0.005)
        self.assertEqual(analytics['line_chart']['daily_performance'][-1], 0.005)
        self.assertEqual(analytics['category_stats']['daily']['avg_performance'], 0.005)
        tasks_page = self.app.get('/tasks')
        self.assertIn(b'0.005%', tasks_page.data)

    def test_construction_and_destruction_habit_calculations(self):
        self.app.post('/signup', data={
            'username': 'habituser',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        user_id = User.query.filter_by(username='habituser').one().id

        reading = Task(
            user_id=user_id,
            title='Reading',
            category='daily',
            is_measurable=True,
            habit_direction='construction',
            target_value=30,
            unit='pages',
        )
        screen_time = Task(
            user_id=user_id,
            title='Mobile Screen Time',
            category='daily',
            is_measurable=True,
            habit_direction='destruction',
            baseline_value=6,
            target_value=2,
            unit='hours',
        )
        db.session.add_all([reading, screen_time])
        db.session.commit()

        reading_response = self.app.post(
            f'/api/tasks/{reading.id}/toggle',
            json={'actual_value': '20'},
        )
        self.assertEqual(reading_response.status_code, 200)
        self.assertEqual(reading_response.get_json()['task']['performance_percentage'], 66.7)

        at_baseline = self.app.post(
            f'/api/tasks/{screen_time.id}/toggle',
            json={'actual_value': '6'},
        )
        self.assertEqual(at_baseline.status_code, 200)
        self.assertEqual(at_baseline.get_json()['task']['performance_percentage'], 0.0)

        improved = self.app.post(
            f'/api/tasks/{screen_time.id}/toggle',
            json={'actual_value': '4'},
        )
        self.assertEqual(improved.status_code, 200)
        self.assertEqual(improved.get_json()['task']['performance_percentage'], 50.0)

        reached_target = self.app.post(
            f'/api/tasks/{screen_time.id}/toggle',
            json={'actual_value': '2'},
        )
        self.assertEqual(reached_target.status_code, 200)
        self.assertEqual(reached_target.get_json()['task']['performance_percentage'], 100.0)

        deteriorated = self.app.post(
            f'/api/tasks/{screen_time.id}/toggle',
            json={'actual_value': '7'},
        )
        self.assertEqual(deteriorated.status_code, 200)
        deteriorated_task = deteriorated.get_json()['task']
        self.assertEqual(deteriorated_task['performance_percentage'], 0.0)
        self.assertTrue(deteriorated_task['is_deteriorating'])

        below_target = self.app.post(
            f'/api/tasks/{screen_time.id}/toggle',
            json={'actual_value': '1'},
        )
        self.assertEqual(below_target.status_code, 200)
        self.assertEqual(below_target.get_json()['task']['performance_percentage'], 100.0)

        history = DailyGoalProgress.query.filter_by(
            task_id=screen_time.id,
            user_id=user_id,
        ).all()
        self.assertEqual(len(history), 1)

        analytics = self.app.get('/api/analytics?period=today').get_json()
        self.assertEqual(analytics['destruction']['total'], 1)
        individual = {item['name']: item for item in analytics['individual']}
        self.assertEqual(individual['Mobile Screen Time']['achievement'], 100.0)


if __name__ == '__main__':
    unittest.main()
