import { useState, useEffect } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Edit2, Trash2, ArrowLeft, Calendar, MapPin, Users, LogIn, LogOut } from 'lucide-react';
import toast from 'react-hot-toast';
import useBasePath from '../../hooks/useBasePath';

export default function EventDetail() {
  const base = useBasePath();
  const navigate = useNavigate();
  const { id } = useParams();
  const [event, setEvent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [userRole, setUserRole] = useState(null);
  const [isRegistered, setIsRegistered] = useState(false);

  const getUserRole = async () => {
    try {
      const response = await api.get('/auth/user-role/');
      setUserRole(response.data.role);
    } catch (err) {
      console.error('Failed to get user role', err);
    }
  };

  const checkRegistration = async () => {
    try {
      const response = await api.get('/events/registrations/my_registrations/');
      const myRegistration = response.data.results?.find((r) => r.event === parseInt(id)) || response.data.find((r) => r.event === parseInt(id));
      setIsRegistered(!!myRegistration);
    } catch {
      console.error('Failed to check registration status');
    }
  };

  const loadEvent = async () => {
    try {
      const response = await api.get(`/events/events/${id}/`);
      setEvent(response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load event');
      toast.error('Failed to load event');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      loadEvent();
      getUserRole();
      checkRegistration();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const handlePublish = async () => {
    try {
      setSubmitting(true);
      await api.post(`/events/events/${id}/publish/`);
      toast.success('Event published successfully');
      loadEvent();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to publish');
    } finally {
      setSubmitting(false);
    }
  };

  const handleUnpublish = async () => {
    try {
      setSubmitting(true);
      await api.post(`/events/events/${id}/unpublish/`);
      toast.success('Event unpublished successfully');
      loadEvent();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to unpublish');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm('Are you sure you want to delete this event?')) {
      return;
    }

    try {
      setSubmitting(true);
      await api.delete(`/events/events/${id}/`);
      toast.success('Event deleted successfully');
      // Add slight delay to ensure backend has time to process
      setTimeout(() => {
        navigate(`${base}/events`);
      }, 500);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete event');
      setSubmitting(false);
    }
  };

  const handleRegister = async () => {
    try {
      setSubmitting(true);
      await api.post('/events/registrations/', { event: parseInt(id) });
      toast.success('Registered for event successfully');
      setIsRegistered(true);
      loadEvent();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to register');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    try {
      setSubmitting(true);
      const response = await api.get('/events/registrations/my_registrations/');
      const myRegistration = response.data.results?.find((r) => r.event === parseInt(id)) || response.data.find((r) => r.event === parseInt(id));
      if (myRegistration) {
        await api.post(`/events/registrations/${myRegistration.id}/cancel/`);
        toast.success('Registration cancelled');
        setIsRegistered(false);
        loadEvent();
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to cancel registration');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-4xl space-y-4">
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-2 px-4 py-2 text-primary hover:bg-primary/10 rounded-lg transition"
        >
          <ArrowLeft size={20} />
          Go Back
        </button>
        <div className="bg-danger/10 border border-danger/30 rounded-lg p-6">
          <div className="flex items-start gap-3">
            <AlertCircle className="text-danger mt-1" size={24} />
            <div>
              <h2 className="text-lg font-semibold text-danger mb-2">Unable to Load Event</h2>
              <p className="text-danger mb-3">{error}</p>
              <p className="text-sm text-danger">The event may have been deleted or you don't have permission to view it.</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!event) {
    return <div className="text-ink-secondary">Event not found</div>;
  }

  const isFacultyOrAdmin = userRole === 'FACULTY' || userRole === 'ADMIN';
  const isUpcoming = new Date(event.start_datetime) > new Date();
  const isFull = event.max_participants && event.current_participants >= event.max_participants;

  const formatDateTime = (dateString) => {
    if (!dateString) return 'Invalid Date';
    try {
      return new Date(dateString).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return 'Invalid Date';
    }
  };

  return (
    <div className="max-w-4xl">
      {/* Header */}
      <div className="flex items-center gap-4 mb-6">
        <button
          onClick={() => navigate(-1)}
          className="p-2 hover:bg-surface-secondary rounded-lg transition"
        >
          <ArrowLeft size={24} className="text-ink-secondary" />
        </button>
        <h1 className="text-3xl font-bold text-ink">{event.title}</h1>
      </div>

      <div className="grid gap-6">
        {/* Main Content */}
        <div className="bg-surface rounded-lg border border-line p-6">
          {/* Status Bar */}
          <div className="flex flex-wrap items-center gap-3 mb-6 pb-6 border-b border-line">
            {!event.is_published ? (
              <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
                Draft
              </span>
            ) : (
              <span className="px-3 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                Published
              </span>
            )}

            {isUpcoming ? (
              <span className="px-3 py-1 bg-primary/15 text-primary-dark text-xs font-semibold rounded-full">
                Upcoming
              </span>
            ) : (
              <span className="px-3 py-1 bg-surface-secondary text-ink text-xs font-semibold rounded-full">
                Past
              </span>
            )}

            {isFacultyOrAdmin && (
              <div className="flex gap-2 ml-auto">
                <Link
                  to={`${base}/events/${id}/edit`}
                  className="p-2 hover:bg-surface-secondary rounded-lg transition"
                  title="Edit"
                >
                  <Edit2 size={18} className="text-primary" />
                </Link>
                {!event.is_published ? (
                  <button
                    onClick={handlePublish}
                    disabled={submitting}
                    className="px-3 py-1 bg-success hover:bg-success/90 text-white text-xs font-semibold rounded-lg transition disabled:opacity-50"
                  >
                    Publish
                  </button>
                ) : (
                  <button
                    onClick={handleUnpublish}
                    disabled={submitting}
                    className="px-3 py-1 bg-warning hover:bg-warning/90 text-white text-xs font-semibold rounded-lg transition disabled:opacity-50"
                  >
                    Unpublish
                  </button>
                )}
                <button
                  onClick={handleDelete}
                  disabled={submitting}
                  className="p-2 hover:bg-danger/20 rounded-lg transition disabled:opacity-50"
                  title="Delete"
                >
                  <Trash2 size={18} className="text-danger" />
                </button>
              </div>
            )}
          </div>

          {/* Description */}
          <div className="mb-6">
            <p className="text-ink-secondary whitespace-pre-wrap leading-relaxed">{event.description}</p>
          </div>

          {/* Event Details */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6 pb-6 border-t border-line pt-6">
            <div className="flex items-start gap-3">
              <Calendar className="text-primary mt-1" size={20} />
              <div>
                <p className="text-xs text-ink-secondary font-semibold uppercase">Start Date</p>
                <p className="text-sm font-medium text-ink">
                  {formatDateTime(event.start_datetime)}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Calendar className="text-primary mt-1" size={20} />
              <div>
                <p className="text-xs text-ink-secondary font-semibold uppercase">End Date</p>
                <p className="text-sm font-medium text-ink">
                  {formatDateTime(event.end_datetime)}
                </p>
              </div>
            </div>

            {event.venue && (
              <div className="flex items-start gap-3">
                <MapPin className="text-primary mt-1" size={20} />
                <div>
                  <p className="text-xs text-ink-secondary font-semibold uppercase">Venue</p>
                  <p className="text-sm font-medium text-ink">{event.venue}</p>
                </div>
              </div>
            )}
          </div>

          {/* Registration Info */}
          <div className="flex items-center gap-2 text-sm text-ink-secondary">
            <Users size={16} />
            <span>
              {event.current_participants || 0} registered
              {event.max_participants && ` out of ${event.max_participants}`}
            </span>
          </div>
        </div>

        {/* Faculty Actions */}
        {isFacultyOrAdmin && event.is_published && (
          <div className="bg-surface rounded-lg border border-line p-6">
            <h2 className="text-lg font-semibold text-ink mb-4">Registrations</h2>
            <Link
              to={`${base}/events/${id}/registrations`}
              className="inline-flex items-center gap-2 px-4 py-2 bg-primary hover:bg-primary-dark text-white rounded-lg font-medium transition"
            >
              <Users size={18} />
              View All Registrations
            </Link>
          </div>
        )}

        {/* Student Actions */}
        {userRole === 'STUDENT' && event.is_published && event.is_registration_open && isUpcoming && (
          <div className="bg-primary/10 border border-primary-light rounded-lg p-6">
            {isRegistered ? (
              <button
                onClick={handleCancel}
                disabled={submitting}
                className="inline-flex items-center gap-2 px-6 py-2 bg-danger hover:bg-danger/90 text-white rounded-lg font-medium transition disabled:opacity-50"
              >
                <LogOut size={18} />
                {submitting ? 'Cancelling...' : 'Cancel Registration'}
              </button>
            ) : (
              <button
                onClick={handleRegister}
                disabled={submitting || isFull}
                className="inline-flex items-center gap-2 px-6 py-2 bg-primary hover:bg-primary-dark text-white rounded-lg font-medium transition disabled:opacity-50"
              >
                <LogIn size={18} />
                {submitting ? 'Registering...' : isFull ? 'Event Full' : 'Register for Event'}
              </button>
            )}
            {isFull && <p className="text-sm text-primary-dark mt-2">This event has reached its capacity.</p>}
          </div>
        )}
      </div>
    </div>
  );
}
