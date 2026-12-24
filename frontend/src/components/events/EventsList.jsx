import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Plus, Calendar, MapPin, Users, ChevronRight } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../../context/AuthContext';
import useBasePath from '../../hooks/useBasePath';

export default function EventsList() {
  const base = useBasePath();
  const { user } = useAuth();
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [userRole, setUserRole] = useState(null);

  // Refetch events when component comes into focus (e.g., after returning from detail page)
  const getUserRole = async () => {
    try {
      const response = await api.get('/auth/user-role/');
      setUserRole(response.data.role);
    } catch {
      console.error('Failed to get user role');
    }
  };

  const fetchEvents = async () => {
    try {
      let endpoint = '/events/events/';
      const params = {};

      if (filter === 'upcoming') {
        endpoint = '/events/events/upcoming/';
      } else if (filter === 'past') {
        endpoint = '/events/events/past/';
      }

      if (search) params.search = search;

      const response = await api.get(endpoint, { params });
      setEvents(response.data.results || response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load events');
      toast.error('Failed to load events');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      if (search.length >= 3 || search.length === 0) {
        setLoading(true);
        fetchEvents();
      }
    }, 500);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, filter]);

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      getUserRole();
      fetchEvents();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const handleVisibilityChange = () => {
      if (!document.hidden) {
        fetchEvents();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const isUpcoming = (startDate) => {
    return new Date(startDate) > new Date();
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
      <div className="bg-danger/10 border border-danger/30 rounded-lg p-4 flex items-center gap-3">
        <AlertCircle className="text-danger" size={20} />
        <p className="text-danger">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold text-ink">Events</h1>
        {(userRole === 'FACULTY' || userRole === 'ADMIN') && (
          <Link
            to={`${base}/events/new`}
            className="bg-primary hover:bg-primary-dark text-white px-4 py-2 rounded-lg font-medium transition flex items-center gap-2"
          >
            <Plus size={18} />
            New Event
          </Link>
        )}
      </div>

      {/* Filters */}
      <div className="flex gap-4 flex-wrap">
        <input
          type="text"
          placeholder="Search events... (minimum 3 characters)"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 min-w-xs px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
        />
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
        >
          <option value="all">All Events</option>
          <option value="upcoming">Upcoming</option>
          <option value="past">Past</option>
        </select>
      </div>

      {/* Empty State */}
      {events.length === 0 ? (
        <div className="bg-background border border-line rounded-lg p-12 text-center">
          <Calendar className="mx-auto mb-4 text-ink-muted" size={48} />
          <h3 className="text-lg font-semibold text-ink mb-2">No Events</h3>
          <p className="text-ink-secondary">
            {search ? 'No events match your search' : 'No events available yet'}
          </p>
        </div>
      ) : (
        <div className="grid gap-4">
          {events.map((event) => {
            const upcoming = isUpcoming(event.start_datetime);

            return (
              <Link
                key={event.id}
                to={
                  user?.role === 'STUDENT'
                    ? `/student/events/${event.id}`
                    : `${base}/events/${event.id}`
                }
                className="bg-surface rounded-lg border border-line hover:shadow-md transition p-6"
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <h3 className="text-lg font-semibold text-ink mb-2">{event.title}</h3>
                    <p className="text-ink-secondary text-sm mb-3 line-clamp-2">{event.description}</p>

                    {/* Meta Info */}
                    <div className="flex flex-wrap gap-4 text-sm text-ink-secondary">
                      <div className="flex items-center gap-1">
                        <Calendar size={16} />
                        <span>{formatDate(event.start_datetime)}</span>
                      </div>
                      {event.venue && (
                        <div className="flex items-center gap-1">
                          <MapPin size={16} />
                          <span>{event.venue}</span>
                        </div>
                      )}
                      <div className="flex items-center gap-1">
                        <Users size={16} />
                        <span>{event.current_participants || 0} registered</span>
                      </div>
                    </div>
                  </div>

                  {/* Status Badge */}
                  <div className="flex flex-col items-end gap-2">
                    <div className="flex gap-2">
                      {!event.is_published ? (
                        <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
                          Draft
                        </span>
                      ) : (
                        <span className="px-3 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                          Published
                        </span>
                      )}

                      {upcoming ? (
                        <span className="px-3 py-1 bg-primary/15 text-primary-dark text-xs font-semibold rounded-full">
                          Upcoming
                        </span>
                      ) : (
                        <span className="px-3 py-1 bg-surface-secondary text-ink text-xs font-semibold rounded-full">
                          Past
                        </span>
                      )}
                    </div>

                    <ChevronRight className="text-ink-muted" size={20} />
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
