import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Send, Paperclip, X, CheckCircle, AlertTriangle, Loader2, Sparkles, Zap, Database } from "lucide-react";
import type { ChatMessage, ChatResponse, TriageResponse } from "./types";

const API_BASE = "";

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [attachment, setAttachment] = useState<File | null>(null);
  const [triageResult, setTriageResult] = useState<TriageResponse | null>(null);
  const [readyToSubmit, setReadyToSubmit] = useState(false);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    startConversation();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const startConversation = async () => {
    try {
      const res = await fetch(`${API_BASE}/conversation/start`, { method: "POST" });
      const data = await res.json();
      setConversationId(data.conversation_id);
      setMessages([{
        id: "welcome",
        role: "assistant",
        content: data.message,
        timestamp: new Date()
      }]);
    } catch {
      setMessages([{
        id: "welcome",
        role: "assistant",
        content: "Hi! I'm here to help you with any technical issues. What seems to be the problem?",
        timestamp: new Date()
      }]);
    }
  };

  const handleSend = async () => {
    if (!input.trim() && !attachment) return;
    
    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: "user",
      content: input.trim(),
      timestamp: new Date(),
      attachment: attachment ? { name: attachment.name, type: attachment.type } : undefined
    };
    
    setMessages(prev => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);

    try {
      if (attachment && conversationId) {
        const formData = new FormData();
        formData.append("file", attachment);
        await fetch(`${API_BASE}/conversation/${conversationId}/upload`, {
          method: "POST",
          body: formData
        });
        setAttachment(null);
      }

      const res = await fetch(`${API_BASE}/conversation/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: conversationId,
          message: userMessage.content,
          has_attachment: !!userMessage.attachment
        })
      });

      const data: ChatResponse = await res.json();
      
      if (!conversationId) {
        setConversationId(data.conversation_id);
      }

      // Handle empty message from API
      const messageContent = data.message && data.message.trim() 
        ? data.message 
        : "I understand. Could you tell me more about your issue?";

      const assistantMessage: ChatMessage = {
        id: Date.now().toString() + "-assistant",
        role: "assistant",
        content: messageContent,
        timestamp: new Date(),
        metadata: {
          suggested_action: data.suggested_action || undefined,
          is_off_topic: data.is_off_topic,
          ready_to_triage: data.ready_to_triage,
          issue_type: data.issue_type,
          kb_matches: data.kb_matches
        }
      };

      setMessages(prev => [...prev, assistantMessage]);
      setReadyToSubmit(data.ready_to_triage);

    } catch {
      setMessages(prev => [...prev, {
        id: Date.now().toString() + "-error",
        role: "assistant",
        content: "I'm having trouble connecting. Please try again.",
        timestamp: new Date()
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmitTicket = async () => {
    if (!conversationId) return;
    setIsLoading(true);

    try {
      const res = await fetch(`${API_BASE}/conversation/${conversationId}/submit`, {
        method: "POST"
      });
      const data: TriageResponse = await res.json();
      setTriageResult(data);
    } catch {
      alert("Failed to submit ticket. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (file.size > 10 * 1024 * 1024) {
        alert("File too large. Maximum 10MB allowed.");
        return;
      }
      setAttachment(file);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (triageResult) {
    return <TriageResultView result={triageResult} onReset={() => {
      setTriageResult(null);
      setMessages([]);
      setConversationId(null);
      setReadyToSubmit(false);
      startConversation();
    }} />;
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white flex flex-col">
      {/* Ambient background */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-1/4 -left-32 w-96 h-96 bg-indigo-500/10 rounded-full blur-[128px] animate-float" />
        <div className="absolute bottom-1/4 -right-32 w-96 h-96 bg-purple-500/10 rounded-full blur-[128px] animate-float" style={{ animationDelay: "-3s" }} />
      </div>

      {/* Header */}
      <header className="relative z-10 border-b border-white/5 backdrop-blur-sm">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center gap-3">
          <motion.div 
            className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center relative overflow-hidden"
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
          >
            <motion.div
              className="absolute inset-0 bg-gradient-to-tr from-white/0 via-white/20 to-white/0"
              animate={{ x: ["-100%", "100%"] }}
              transition={{ duration: 2, repeat: Infinity, repeatDelay: 3 }}
            />
            <motion.div
              animate={{ rotate: [0, 5, -5, 0] }}
              transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
            >
              <Sparkles className="w-5 h-5 relative z-10" />
            </motion.div>
          </motion.div>
          <div>
            <h1 className="font-semibold text-lg">Support Assistant</h1>
            <p className="text-xs text-white/40">Powered by AI</p>
          </div>
        </div>
      </header>

      {/* Messages */}
      <main className="flex-1 relative z-10 overflow-y-auto">
        <div className="max-w-3xl mx-auto px-6 py-8 space-y-6">
          <AnimatePresence mode="popLayout">
            {messages.map((msg) => (
              <MessageBubble key={msg.id} message={msg} />
            ))}
          </AnimatePresence>
          
          {isLoading && <LoadingIndicator />}
          
          <div ref={messagesEndRef} />
        </div>
      </main>

      {/* Ready to submit banner */}
      <AnimatePresence>
        {readyToSubmit && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 20 }}
            className="relative z-10 border-t border-white/5 bg-indigo-500/10 backdrop-blur-sm"
          >
            <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <CheckCircle className="w-5 h-5 text-emerald-400" />
                <span className="text-sm">Ready to create your support ticket</span>
              </div>
              <button
                onClick={handleSubmitTicket}
                disabled={isLoading}
                className="px-4 py-2 bg-gradient-to-r from-indigo-500 to-purple-600 rounded-lg text-sm font-medium hover:opacity-90 transition-opacity disabled:opacity-50"
              >
                {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : "Submit Ticket"}
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Input */}
      <footer className="relative z-10 border-t border-white/5 backdrop-blur-sm">
        <div className="max-w-3xl mx-auto px-6 py-4">
          {attachment && (
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="mb-3 inline-flex items-center gap-2 px-3 py-2 bg-white/5 rounded-lg text-sm"
            >
              <Paperclip className="w-4 h-4 text-white/40" />
              <span className="text-white/60 truncate max-w-[200px]">{attachment.name}</span>
              <button onClick={() => setAttachment(null)} className="text-white/40 hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </motion.div>
          )}
          
          <div className="flex gap-3 items-end">
            <button
              onClick={() => fileInputRef.current?.click()}
              className="p-3 rounded-xl bg-white/5 hover:bg-white/10 transition-colors text-white/40 hover:text-white"
            >
              <Paperclip className="w-5 h-5" />
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*,.pdf"
              onChange={handleFileSelect}
              className="hidden"
            />
            
            <div className="flex-1 relative">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Describe your issue..."
                rows={1}
                className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-xl resize-none focus:outline-none focus:border-indigo-500/50 placeholder:text-white/30 transition-colors"
                style={{ minHeight: "48px", maxHeight: "120px" }}
              />
            </div>
            
            <button
              onClick={handleSend}
              disabled={(!input.trim() && !attachment) || isLoading}
              className="p-3 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 hover:opacity-90 transition-opacity disabled:opacity-30 disabled:cursor-not-allowed"
            >
              <Send className="w-5 h-5" />
            </button>
          </div>
          
          <p className="mt-3 text-xs text-center text-white/20">
            Press Enter to send · Attach images or PDFs for faster resolution
          </p>
        </div>
      </footer>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 15, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9 }}
      transition={{ 
        duration: 0.3, 
        ease: [0.23, 1, 0.32, 1],
        scale: { type: "spring", stiffness: 400, damping: 25 }
      }}
      className={`flex gap-3 ${isUser ? "flex-row-reverse" : ""}`}
    >
      {!isUser && (
        <motion.div 
          className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center flex-shrink-0 relative overflow-hidden"
          initial={{ scale: 0, rotate: -180 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: "spring", stiffness: 260, damping: 20, delay: 0.1 }}
        >
          <motion.div
            className="absolute inset-0 bg-gradient-to-tr from-white/20 to-transparent"
            animate={{ rotate: 360 }}
            transition={{ duration: 8, repeat: Infinity, ease: "linear" }}
          />
          <Sparkles className="w-4 h-4 relative z-10" />
        </motion.div>
      )}
      
      <div className={`max-w-[80%] ${isUser ? "items-end" : "items-start"}`}>
        <motion.div
          initial={{ opacity: 0, x: isUser ? 20 : -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.3, delay: 0.1 }}
          className={`px-4 py-3 rounded-2xl ${
            isUser 
              ? "bg-gradient-to-r from-indigo-500 to-purple-600 rounded-tr-sm" 
              : "bg-white/5 rounded-tl-sm backdrop-blur-sm border border-white/5"
          }`}
        >
          <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{message.content}</p>
          
          {message.attachment && (
            <motion.div 
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.2 }}
              className="mt-2 flex items-center gap-2 text-sm opacity-70"
            >
              <Paperclip className="w-3 h-3" />
              <span>{message.attachment.name}</span>
            </motion.div>
          )}
        </motion.div>
        
        {message.metadata?.suggested_action === "upload_file" && (
          <motion.div
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4, type: "spring" }}
            className="mt-2 text-xs text-indigo-400 flex items-center gap-1"
          >
            <motion.div
              animate={{ rotate: [0, 10, -10, 0] }}
              transition={{ duration: 0.5, delay: 0.6 }}
            >
              <Paperclip className="w-3 h-3" />
            </motion.div>
            Tip: Upload a screenshot for faster help
          </motion.div>
        )}
        
        {/* Issue Type Badge */}
        {message.metadata?.issue_type && (
          <motion.div
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.3 }}
            className={`mt-2 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
              message.metadata.issue_type === "known_issue"
                ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                : "bg-amber-500/20 text-amber-300 border border-amber-500/30"
            }`}
          >
            {message.metadata.issue_type === "known_issue" ? (
              <>
                <Database className="w-3 h-3" />
                Known Issue
              </>
            ) : (
              <>
                <Zap className="w-3 h-3" />
                New Issue
              </>
            )}
          </motion.div>
        )}
        
        {/* KB Matches for Known Issues - just title, no percentage */}
        {message.metadata?.issue_type === "known_issue" && message.metadata?.kb_matches && message.metadata.kb_matches.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4 }}
            className="mt-2 p-2 bg-emerald-500/10 border border-emerald-500/20 rounded-lg"
          >
            <p className="text-xs text-emerald-300/70 mb-1">Reference in Knowledge Base:</p>
            <p className="text-sm text-emerald-200">{message.metadata.kb_matches[0].title}</p>
          </motion.div>
        )}
      </div>
    </motion.div>
  );
}

function TriageResultView({ result, onReset }: { result: TriageResponse; onReset: () => void }) {
  const severityColors = {
    Low: "text-emerald-400 bg-emerald-400/10",
    Medium: "text-amber-400 bg-amber-400/10",
    High: "text-orange-400 bg-orange-400/10",
    Critical: "text-red-400 bg-red-400/10"
  };

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      {/* Ambient background */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-1/4 -left-32 w-96 h-96 bg-emerald-500/10 rounded-full blur-[128px]" />
        <div className="absolute bottom-1/4 -right-32 w-96 h-96 bg-indigo-500/10 rounded-full blur-[128px]" />
      </div>

      <div className="relative z-10 max-w-2xl mx-auto px-6 py-12">
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.4 }}
        >
          {/* Success header */}
          <div className="text-center mb-10">
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ type: "spring", delay: 0.2 }}
              className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center"
            >
              <CheckCircle className="w-8 h-8" />
            </motion.div>
            <h1 className="text-2xl font-semibold mb-2">Ticket Created</h1>
            <p className="text-white/40">Your issue has been logged and categorized</p>
            {result.ticket_id && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.4 }}
                className="mt-4 inline-block px-4 py-2 bg-indigo-500/20 border border-indigo-500/30 rounded-lg"
              >
                <span className="text-xs text-white/50">Ticket ID</span>
                <p className="text-lg font-mono text-indigo-300">{result.ticket_id}</p>
              </motion.div>
            )}
          </div>

          {/* Result card */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            className="bg-white/5 border border-white/10 rounded-2xl p-6 space-y-6"
          >
            {/* Tags */}
            <div className="flex flex-wrap gap-2">
              <span className="px-3 py-1 rounded-full text-sm bg-indigo-500/20 text-indigo-300">
                {result.category}
              </span>
              <span className={`px-3 py-1 rounded-full text-sm ${severityColors[result.severity]}`}>
                {result.severity}
              </span>
              <span className={`px-3 py-1 rounded-full text-sm ${
                result.issue_type === "known_issue" 
                  ? "bg-emerald-500/20 text-emerald-300" 
                  : "bg-purple-500/20 text-purple-300"
              }`}>
                {result.issue_type === "known_issue" ? "Known Issue" : "New Issue"}
              </span>
            </div>

            {/* Summary */}
            <div>
              <h3 className="text-sm font-medium text-white/40 mb-2">Summary</h3>
              <p className="text-[15px] leading-relaxed">{result.summary}</p>
            </div>

            {/* Next step */}
            <div className="p-4 bg-indigo-500/10 border border-indigo-500/20 rounded-xl">
              <div className="flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-indigo-400 flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-sm font-medium text-indigo-300 mb-1">Next Step</h3>
                  <p className="text-sm text-white/70">{result.next_step}</p>
                </div>
              </div>
            </div>

            {/* Suggested Steps */}
            {result.suggested_steps && (
              <div className="p-4 bg-emerald-500/10 border border-emerald-500/20 rounded-xl">
                <h3 className="text-sm font-medium text-emerald-300 mb-2">Suggested Steps</h3>
                <p className="text-sm text-white/70 whitespace-pre-line">{result.suggested_steps}</p>
              </div>
            )}
          </motion.div>

          {/* Reset button */}
          <motion.button
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.6 }}
            onClick={onReset}
            className="mt-8 w-full py-3 rounded-xl bg-white/5 hover:bg-white/10 transition-colors text-white/60 hover:text-white"
          >
            Submit Another Issue
          </motion.button>
        </motion.div>
      </div>
    </div>
  );
}

function LoadingIndicator() {
  const [phase, setPhase] = useState<"thinking" | "typing">("thinking");
  
  useEffect(() => {
    const timer = setTimeout(() => {
      setPhase("typing");
    }, 1500);
    
    return () => clearTimeout(timer);
  }, []);
  
  const statusText = phase === "thinking" ? "thinking..." : "typing...";
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex gap-3"
    >
      <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center flex-shrink-0 relative">
        <motion.div
          className="absolute inset-0 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600"
          animate={{ scale: [1, 1.2, 1], opacity: [1, 0.5, 1] }}
          transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
        />
        <Sparkles className="w-4 h-4 relative z-10" />
      </div>
      <div className="bg-white/5 rounded-2xl rounded-tl-sm px-4 py-3 backdrop-blur-sm border border-white/5">
        <div className="flex gap-1.5 items-center">
          {phase === "thinking" ? (
            <>
              <motion.div
                className="w-2 h-2 bg-indigo-400 rounded-full"
                animate={{ scale: [0.8, 1.2, 0.8], opacity: [0.5, 1, 0.5] }}
                transition={{ duration: 1, repeat: Infinity, ease: "easeInOut", delay: 0 }}
              />
              <motion.div
                className="w-2 h-2 bg-purple-400 rounded-full"
                animate={{ scale: [0.8, 1.2, 0.8], opacity: [0.5, 1, 0.5] }}
                transition={{ duration: 1, repeat: Infinity, ease: "easeInOut", delay: 0.2 }}
              />
              <motion.div
                className="w-2 h-2 bg-pink-400 rounded-full"
                animate={{ scale: [0.8, 1.2, 0.8], opacity: [0.5, 1, 0.5] }}
                transition={{ duration: 1, repeat: Infinity, ease: "easeInOut", delay: 0.4 }}
              />
            </>
          ) : (
            <>
              <motion.div
                className="w-1.5 h-4 bg-emerald-400 rounded-full"
                animate={{ scaleY: [0.3, 1, 0.3], opacity: [0.6, 1, 0.6] }}
                transition={{ duration: 0.6, repeat: Infinity, ease: "easeInOut", delay: 0 }}
              />
              <motion.div
                className="w-1.5 h-4 bg-emerald-400 rounded-full"
                animate={{ scaleY: [0.3, 1, 0.3], opacity: [0.6, 1, 0.6] }}
                transition={{ duration: 0.6, repeat: Infinity, ease: "easeInOut", delay: 0.15 }}
              />
              <motion.div
                className="w-1.5 h-4 bg-emerald-400 rounded-full"
                animate={{ scaleY: [0.3, 1, 0.3], opacity: [0.6, 1, 0.6] }}
                transition={{ duration: 0.6, repeat: Infinity, ease: "easeInOut", delay: 0.3 }}
              />
            </>
          )}
          <AnimatePresence mode="wait">
            <motion.span 
              key={phase}
              initial={{ opacity: 0, x: -5 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 5 }}
              className={`ml-2 text-xs ${phase === "typing" ? "text-emerald-400/70" : "text-white/40"}`}
            >
              {statusText}
            </motion.span>
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}