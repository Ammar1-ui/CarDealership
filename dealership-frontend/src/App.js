import React, { useState, useRef, useEffect } from 'react';
import { Send, Car, DollarSign, Gauge, Users, Shield, Sparkles } from 'lucide-react';

export default function CarDealershipChatbot() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: 'Hi! I\'m your Kia dealership assistant. I can help you find the perfect vehicle based on safety, features, mileage, seating, price, and more. What are you looking for today?',
      vehicles: []
    }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [stats, setStats] = useState(null);
  const messagesEndRef = useRef(null);
  
  const API_URL = 'https://cee3fb32a344.ngrok-free.app';

  useEffect(() => {
    fetchStats();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const fetchStats = async () => {
    try {
      const response = await fetch(`${API_URL}/inventory-stats`);
      const data = await response.json();
      setStats(data);
    } catch (error) {
      console.error('Failed to fetch stats:', error);
    }
  };

  const sendMessage = async () => {
    if (!input.trim()) return;

    const userMessage = { role: 'user', content: input };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: input,
          conversation_history: messages.map(m => ({ role: m.role, content: m.content }))
        })
      });

      const data = await response.json();
      
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.response,
        vehicles: data.vehicles || [],
        sql_query: data.sql_query
      }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please make sure the API server is running on localhost:8000.',
        vehicles: []
      }]);
    } finally {
      setLoading(false);
    }
  };

  const quickQuestions = [
    { icon: Shield, text: 'Show me the safest SUVs', color: 'bg-blue-500' },
    { icon: Users, text: 'Need 7-passenger vehicle under $50k', color: 'bg-green-500' },
    { icon: Gauge, text: 'Best fuel economy vehicles', color: 'bg-purple-500' },
    { icon: DollarSign, text: 'Most affordable new cars', color: 'bg-orange-500' }
  ];

  const formatPrice = (price) => {
    return price ? price.replace(' USD', '') : 'N/A';
  };

  const formatMileage = (mileage) => {
    return mileage || 'N/A';
  };

  return (
    <div className="flex flex-col h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      {/* Header */}
      <div className="bg-gradient-to-r from-blue-600 to-blue-700 text-white p-6 shadow-lg">
        <div className="max-w-6xl mx-auto">
          <div className="flex items-center gap-3 mb-2">
            <Car className="w-8 h-8" />
            <h1 className="text-3xl font-bold">Car Dealership Assistant</h1>
          </div>
          <p className="text-blue-100">Intelligent vehicle search powered by AI</p>
          {stats && (
            <div className="flex gap-6 mt-4 text-sm">
              <div className="bg-blue-500/30 px-4 py-2 rounded-lg">
                <span className="font-semibold">{stats.total_vehicles}</span> Vehicles Available
              </div>
              <div className="bg-blue-500/30 px-4 py-2 rounded-lg">
                All New 2025 Models
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Messages Container */}
      <div className="flex-1 overflow-y-auto p-6">
        <div className="max-w-4xl mx-auto space-y-6">
          {messages.map((msg, idx) => (
            <div key={idx}>
              <div className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-3xl rounded-2xl p-4 ${
                  msg.role === 'user' 
                    ? 'bg-blue-600 text-white ml-12' 
                    : 'bg-white shadow-md mr-12'
                }`}>
                  {msg.role === 'assistant' && (
                    <div className="flex items-center gap-2 mb-2 text-blue-600">
                      <Sparkles className="w-5 h-5" />
                      <span className="font-semibold">AI Assistant</span>
                    </div>
                  )}
                  <div className="whitespace-pre-wrap">{msg.content}</div>
                  
                  {msg.vehicles && msg.vehicles.length > 0 && (
                    <div className="mt-4 space-y-3">
                      <div className="font-semibold text-lg border-t pt-3 text-slate-800">
                        Recommended Vehicles:
                      </div>
                      {msg.vehicles.map((vehicle, vIdx) => (
                        <div key={vIdx} className="bg-gradient-to-r from-slate-50 to-slate-100 rounded-xl p-4 border border-slate-200 hover:shadow-lg transition-shadow">
                          <div className="flex items-start gap-4">
                            {vehicle.image_link && (
                              <img 
                                src={vehicle.image_link} 
                                alt={`${vehicle.brand} ${vehicle.model}`}
                                className="w-32 h-24 object-cover rounded-lg"
                                onError={(e) => e.target.style.display = 'none'}
                              />
                            )}
                            <div className="flex-1">
                              <h3 className="font-bold text-lg text-slate-800">
                                {vehicle.year} {vehicle.brand} {vehicle.model} {vehicle.trim}
                              </h3>
                              <div className="grid grid-cols-2 gap-2 mt-2 text-sm">
                                <div className="flex items-center gap-1">
                                  <DollarSign className="w-4 h-4 text-green-600" />
                                  <span className="font-semibold text-green-700">
                                    ${formatPrice(vehicle.price)}
                                  </span>
                                </div>
                                <div className="flex items-center gap-1">
                                  <Gauge className="w-4 h-4 text-blue-600" />
                                  <span className="text-slate-600">{formatMileage(vehicle.mileage)}</span>
                                </div>
                              </div>
                              <div className="mt-2 flex flex-wrap gap-2">
                                {vehicle.body_style && (
                                  <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded text-xs font-medium">
                                    {vehicle.body_style}
                                  </span>
                                )}
                                {vehicle.engine && (
                                  <span className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs font-medium">
                                    {vehicle.engine}
                                  </span>
                                )}
                                {vehicle.color && (
                                  <span className="px-2 py-1 bg-purple-100 text-purple-700 rounded text-xs font-medium">
                                    {vehicle.color}
                                  </span>
                                )}
                              </div>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
          
          {loading && (
            <div className="flex justify-start">
              <div className="bg-white rounded-2xl p-4 shadow-md">
                <div className="flex items-center gap-2 text-blue-600">
                  <Sparkles className="w-5 h-5 animate-pulse" />
                  <span>AI is thinking...</span>
                </div>
              </div>
            </div>
          )}
          
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Quick Questions */}
      {messages.length === 1 && (
        <div className="px-6 pb-4">
          <div className="max-w-4xl mx-auto">
            <p className="text-sm text-slate-600 mb-3 font-medium">Quick questions:</p>
            <div className="grid grid-cols-2 gap-3">
              {quickQuestions.map((q, idx) => (
                <button
                  key={idx}
                  onClick={() => setInput(q.text)}
                  className={`flex items-center gap-3 p-4 ${q.color} text-white rounded-xl hover:opacity-90 transition-opacity text-left shadow-md`}
                >
                  <q.icon className="w-5 h-5 flex-shrink-0" />
                  <span className="text-sm font-medium">{q.text}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Input Area */}
      <div className="bg-white border-t border-slate-200 p-6 shadow-lg">
        <div className="max-w-4xl mx-auto">
          <div className="flex gap-3">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
              placeholder="Ask about safety, features, price, seating, or any vehicle needs..."
              className="flex-1 px-6 py-4 border-2 border-slate-200 rounded-xl focus:outline-none focus:border-blue-500 text-lg"
              disabled={loading}
            />
            <button
              onClick={sendMessage}
              disabled={loading || !input.trim()}
              className="bg-blue-600 text-white px-8 py-4 rounded-xl hover:bg-blue-700 disabled:bg-slate-300 disabled:cursor-not-allowed transition-colors flex items-center gap-2 font-semibold shadow-md"
            >
              <Send className="w-5 h-5" />
              Send
            </button>
          </div>
          <p className="text-xs text-slate-500 mt-3 text-center">
            Powered by AI • Real-time inventory • Updated nightly
          </p>
        </div>
      </div>
    </div>
  );
}