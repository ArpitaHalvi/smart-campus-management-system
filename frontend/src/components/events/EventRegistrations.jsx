import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, ArrowLeft, Users } from 'lucide-react';
import toast from 'react-hot-toast';

export default function EventRegistrations() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [registrations, setRegistrations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchRegistrations = async () => {
    try {
      const response = await api.get(`/events/events/${id}/registrations/`);
      setRegistrations(response.data.results || response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load registrations');
      toast.error('Failed to load registrations');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      fetchRegistrations();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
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
      <div className="flex items-center gap-4 mb-6">
        <button
          onClick={() => navigate(-1)}
          className="p-2 hover:bg-surface-secondary rounded-lg transition"
        >
          <ArrowLeft size={24} className="text-ink-secondary" />
        </button>
        <h1 className="text-3xl font-bold text-ink">Event Registrations</h1>
      </div>

      {registrations.length === 0 ? (
        <div className="bg-background border border-line rounded-lg p-12 text-center">
          <Users className="mx-auto mb-4 text-ink-muted" size={48} />
          <h3 className="text-lg font-semibold text-ink mb-2">No Registrations</h3>
          <p className="text-ink-secondary">No one has registered for this event yet.</p>
        </div>
      ) : (
        <div className="bg-surface rounded-lg border border-line overflow-hidden">
          <table className="w-full">
            <thead className="bg-background border-b border-line">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-semibold text-ink-secondary uppercase">
                  Student Name
                </th>
                <th className="px-6 py-3 text-left text-xs font-semibold text-ink-secondary uppercase">
                  Email
                </th>
                <th className="px-6 py-3 text-left text-xs font-semibold text-ink-secondary uppercase">
                  Registered At
                </th>
                <th className="px-6 py-3 text-center text-xs font-semibold text-ink-secondary uppercase">
                  Status
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {registrations.map((reg) => (
                <tr key={reg.id} className="hover:bg-background transition">
                  <td className="px-6 py-4">
                    <span className="text-sm font-medium text-ink">
                      {reg.student_name || 'Anonymous'}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-sm text-ink-secondary">
                    {reg.student_email || '-'}
                  </td>
                  <td className="px-6 py-4 text-sm text-ink-secondary">
                    {formatDate(reg.registered_at)}
                  </td>
                  <td className="px-6 py-4 text-center">
                    {reg.is_cancelled ? (
                      <span className="px-2 py-1 bg-danger/15 text-danger text-xs font-semibold rounded-full">
                        Cancelled
                      </span>
                    ) : (
                      <span className="px-2 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                        Registered
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
