"use client";

import { useState, useEffect, useRef } from 'react';
import { Send, HeartPulse, User, Loader2 } from 'lucide-react';
import axios from 'axios';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020/api/v1";

export default function Chat() {
  const [messages, setMessages] = useState<{ role: 'user' | 'assistant', content: string }[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [model, setModel] = useState('gemini-flash-latest');
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMsg }]);
    setLoading(true);

    try {
      const response = await axios.post(`${API_BASE}/chat`, {
        message: userMsg,
        history: messages.map(m => ({ role: m.role, content: m.content })),
        model: model
      });

      setMessages(prev => [...prev, { role: 'assistant', content: response.data.response }]);
    } catch (error: any) {
      console.error("Chat error:", error);
      if (error.response?.status === 429) {
        setMessages(prev => [...prev, { role: 'assistant', content: "Rate limit reached. Please try again shortly." }]);
      } else {
        setMessages(prev => [...prev, { role: 'assistant', content: "Sorry, I encountered an error. Check the backend logs." }]);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full glass rounded-3xl overflow-hidden animate-fade-in">
      {/* Header */}
      <div className="p-6 border-b border-glass-border flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-primary/20 rounded-xl">
            <HeartPulse className="text-primary" size={24} />
          </div>
          <div>
            <h2 className="font-bold text-lg">CareWise AI AI</h2>
            <p className="text-xs text-secondary">Compliance & Care Intelligence</p>
          </div>
        </div>
        
        <select 
          value={model} 
          onChange={(e) => setModel(e.target.value)}
          title="Select AI Model"
          className="bg-card-bg border border-glass-border rounded-xl px-3 py-1.5 text-sm focus:outline-none focus:border-primary/50 cursor-pointer text-secondary hover:text-white transition-colors"
        >
          <option value="gemini-flash-latest">Gemini Flash Latest</option>
          <option value="gemini-pro-latest">Gemini Pro Latest</option>
          <option value="gemini-3-flash">Gemini 3 Flash</option>
          <option value="gemini-3-pro">Gemini 3 Pro</option>
        </select>
      </div>

      {/* Messages */}
      <div 
        ref={scrollRef}
        className="flex-1 overflow-y-auto p-6 space-y-4 custom-scrollbar"
      >
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center space-y-8 animate-fade-in">
            <div className="space-y-4 opacity-50 flex flex-col items-center">
              <HeartPulse size={48} />
              <p className="max-w-[280px]">I can help with compliance readiness, incidents, staffing, and uploaded framework documents.</p>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 w-full max-w-2xl px-4">
              {[
                "Is the London branch CQC-ready? Summarize its status.",
                "What are the best practices for Dementia care according to our guidelines?",
                "Can you get the care plan for Alice Wilson and add a note that she needs a new mobility frame?",
                "What forms of infection control PPE are required during an outbreak?",
                "Are there any critical open incidents across all branches?",
                "Summarize our HIPAA and GDPR data privacy framework."
              ].map((query, i) => (
                <button
                  key={i}
                  onClick={() => setInput(query)}
                  className="text-left p-4 rounded-xl border border-glass-border hover:border-accent hover:bg-accent/5 transition-all text-xs font-medium bg-card-bg shadow-sm"
                >
                  {query}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((msg, i) => (
          <div 
            key={i} 
            className={`flex items-start gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
          >
            <div className={`p-2 rounded-lg ${msg.role === 'user' ? 'bg-accent/20' : 'bg-primary/20'}`}>
              {msg.role === 'user' ? <User size={16} /> : <HeartPulse size={16} />}
            </div>
            <div className={`max-w-[80%] p-4 rounded-2xl ${
              msg.role === 'user' 
                ? 'bg-accent/10 rounded-tr-none' 
                : 'bg-card-bg rounded-tl-none border border-glass-border'
            }`}>
              <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-2 opacity-50 italic text-sm">
            <Loader2 className="animate-spin" size={16} />
            Analyzing...
          </div>
        )}
      </div>

      {/* Input */}
      <div className="p-6 border-t border-glass-border">
        <div className="relative">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder="Ask about compliance, incidents, or frameworks..."
            className="w-full bg-card-bg border border-glass-border rounded-2xl py-4 pl-6 pr-14 focus:outline-none focus:border-primary/50 transition-colors"
          />
          <button 
            onClick={handleSend}
            disabled={!input.trim() || loading}
            aria-label="Send message"
            title="Send message"
            className="absolute right-3 top-1/2 -translate-y-1/2 p-2 bg-primary hover:bg-primary/80 rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Send size={20} />
          </button>
        </div>
      </div>
    </div>
  );
}
