from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timezone
import math

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    tasks = db.relationship('Task', backref='user', lazy=True, cascade='all, delete-orphan')
    analytics_logs = db.relationship('AnalyticsLog', backref='user', lazy=True, cascade='all, delete-orphan')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Task(db.Model):
    __tablename__ = 'task'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    title = db.Column(db.String(250), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(20), nullable=False, default='daily') # 'long_term', 'short_term', 'daily'
    priority = db.Column(db.String(10), nullable=False, default='medium') # 'high', 'medium', 'low'
    status = db.Column(db.String(20), nullable=False, default='pending') # 'pending', 'completed'
    due_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)
    
    # Measurable vs Non-measurable Task Performance
    is_measurable = db.Column(db.Boolean, default=False)
    habit_direction = db.Column(db.String(20), nullable=False, default='construction')
    baseline_value = db.Column(db.Float, nullable=True)
    target_value = db.Column(db.Float, nullable=True)
    actual_value = db.Column(db.Float, nullable=True)
    unit = db.Column(db.String(50), nullable=True) # 'hours', 'pages', 'reps', 'km', 'mins', etc.
    progress_assessment = db.Column(db.String(30), nullable=True, default='not_started') # 'not_started', 'started', 'partially_completed', 'completed', 'excellent'
    notes = db.Column(db.Text, nullable=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    @property
    def is_overdue(self):
        if self.due_date and self.status == 'pending':
            return self.due_date < date.today()
        return False

    @property
    def is_deteriorating(self):
        if self.habit_direction == 'destruction' and self.actual_value is not None and self.baseline_value is not None:
            return float(self.actual_value) > float(self.baseline_value)
        return False

    @property
    def performance_percentage(self):
        if self.is_measurable and self.actual_value is not None:
            if self.habit_direction == 'destruction':
                if self.baseline_value is not None and self.target_value is not None:
                    baseline = float(self.baseline_value)
                    target = float(self.target_value)
                    actual = float(self.actual_value)
                    if math.isfinite(baseline) and math.isfinite(target) and math.isfinite(actual) and actual >= 0 and baseline != target:
                        raw = ((baseline - actual) / (baseline - target)) * 100.0
                        return round(max(0.0, min(100.0, raw)), 3)
            elif self.target_value and self.target_value > 0:
                val = (float(self.actual_value) / float(self.target_value)) * 100.0
                if math.isfinite(val):
                    bounded_val = max(0.0, min(100.0, val))
                    return round(bounded_val, 1 if bounded_val >= 1 else 3)
            return 0.0
        
        # Non-measurable fallback mapping
        mapping = {
            'excellent': 100.0,
            'completed': 100.0,
            'partially_completed': 60.0,
            'started': 30.0,
            'not_started': 0.0
        }
        if self.status == 'completed':
            return 100.0 if not self.progress_assessment or self.progress_assessment == 'not_started' else mapping.get(self.progress_assessment, 100.0)
        return mapping.get(self.progress_assessment, 0.0)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'description': self.description or '',
            'category': self.category,
            'priority': self.priority,
            'status': self.status,
            'due_date': self.due_date.strftime('%Y-%m-%d') if self.due_date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'is_measurable': self.is_measurable,
            'habit_direction': self.habit_direction or 'construction',
            'baseline_value': self.baseline_value,
            'target_value': self.target_value,
            'actual_value': self.actual_value,
            'unit': self.unit or '',
            'progress_assessment': self.progress_assessment or 'not_started',
            'notes': self.notes or '',
            'is_overdue': self.is_overdue,
            'performance_percentage': self.performance_percentage,
            'is_deteriorating': self.is_deteriorating
        }


class AnalyticsLog(db.Model):
    __tablename__ = 'analytics_log'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id', ondelete='SET NULL'), nullable=True)
    log_date = db.Column(db.Date, nullable=False, default=date.today)
    category = db.Column(db.String(20), nullable=False, default='daily')
    performance_percentage = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(20), nullable=False, default='completed')
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'task_id': self.task_id,
            'log_date': self.log_date.strftime('%Y-%m-%d'),
            'category': self.category,
            'performance_percentage': self.performance_percentage,
            'status': self.status
        }


class DailyGoalProgress(db.Model):
    __tablename__ = 'daily_goal_progress'
    __table_args__ = (
        db.UniqueConstraint('task_id', 'log_date', name='uq_daily_goal_progress_task_date'),
        db.CheckConstraint('actual_value >= 0', name='ck_daily_goal_progress_actual_nonnegative'),
        db.CheckConstraint('target_value_snapshot > 0', name='ck_daily_goal_progress_target_positive'),
        db.CheckConstraint('completion_percentage >= 0', name='ck_daily_goal_progress_percentage_nonnegative'),
        db.Index('idx_goal_progress_user_date', 'user_id', 'log_date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    log_date = db.Column(db.Date, nullable=False)
    actual_value = db.Column(db.Numeric(12, 4), nullable=False)
    target_value_snapshot = db.Column(db.Numeric(12, 4), nullable=False)
    baseline_value_snapshot = db.Column(db.Numeric(12, 4), nullable=True)
    habit_direction_snapshot = db.Column(db.String(20), nullable=False, default='construction')
    unit_snapshot = db.Column(db.String(50), nullable=False)
    completion_percentage = db.Column(db.Numeric(8, 3), nullable=False)
    notes = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
