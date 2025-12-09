const API_BASE = 'http://127.0.0.1:8000/api';

// 通用请求方法
async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '请求失败' }));
    throw new Error(error.detail || '请求失败');
  }

  return response.json();
}

// 知识库类型
interface IKnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  status: 'active' | 'building' | 'inactive';
  created_at: string;
  updated_at: string;
}

// 文档类型
interface IDocument {
  id: string;
  name: string;
  file_type: string;
  size: string;
  knowledge_base_id: string;
  knowledge_base_name: string;
  status: 'processing' | 'completed' | 'failed';
  progress: number;
  uploaded_at: string;
}

// 聊天类型
interface IChatSource {
  content: string;
  source: string;
  score: number | null;
}

interface IChatResponse {
  answer: string;
  sources: IChatSource[];
}

// 设置类型
interface ISystemConfig {
  llm_model: string;
  temperature: number;
  max_tokens: number;
  top_k: number;
  score_threshold: number;
  system_prompt: string;
}

// API对象
const knowledgeBaseApi = {
  list: () => request<IKnowledgeBase[]>('/knowledge-bases'),
  create: (data: { name: string; description?: string }) =>
    request<IKnowledgeBase>('/knowledge-bases', { method: 'POST', body: JSON.stringify(data) }),
  update: (id: string, data: { name?: string; description?: string }) =>
    request<IKnowledgeBase>(`/knowledge-bases/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/knowledge-bases/${id}`, { method: 'DELETE' }),
};

const documentApi = {
  list: (knowledgeBaseId?: string) => {
    const query = knowledgeBaseId ? `?knowledge_base_id=${knowledgeBaseId}` : '';
    return request<IDocument[]>(`/documents${query}`);
  },
  upload: async (file: File, knowledgeBaseId: string) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('knowledge_base_id', knowledgeBaseId);

    const response = await fetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: '上传失败' }));
      throw new Error(error.detail || '上传失败');
    }

    return response.json() as Promise<IDocument>;
  },
  delete: (id: string) => request<void>(`/documents/${id}`, { method: 'DELETE' }),
  preview: (id: string) => request<{ name: string; content: string; file_type: string }>(`/documents/${id}/preview`),
};

// SSE流式事件类型
interface IStreamEvent {
  type: 'sources' | 'content' | 'done';
  data?: IChatSource[] | string;
}

const chatApi = {
  // 流式发送消息
  sendStream: async (
    message: string,
    knowledgeBaseId: string,
    history: { role: string; content: string }[] | undefined,
    documentId: string | undefined,  // 新增：可选的文档ID
    onSources: (sources: IChatSource[]) => void,
    onContent: (content: string) => void,
    onDone: () => void,
    onError: (error: Error) => void
  ) => {
    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message,
          knowledge_base_id: knowledgeBaseId,
          history,
          document_id: documentId || undefined
        }),
      });

      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: '请求失败' }));
        throw new Error(error.detail || '请求失败');
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('无法读取响应流');
      }

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const event: IStreamEvent = JSON.parse(line.slice(6));
              if (event.type === 'sources') {
                onSources(event.data as IChatSource[]);
              } else if (event.type === 'content') {
                onContent(event.data as string);
              } else if (event.type === 'done') {
                onDone();
              }
            } catch (e) {
              console.error('解析SSE事件失败:', e);
            }
          }
        }
      }
    } catch (error) {
      onError(error as Error);
    }
  },
};

const settingsApi = {
  get: () => request<ISystemConfig>('/settings'),
  update: (data: Partial<ISystemConfig>) =>
    request<ISystemConfig>('/settings', { method: 'PUT', body: JSON.stringify(data) }),
};

// 对话类型
interface IConversation {
  id: string;
  title: string;
  knowledge_base_id: string | null;
  knowledge_base_name: string | null;
  created_at: string;
  updated_at: string;
}

interface IMessage {
  id: string;
  conversation_id: string;
  role: string;
  content: string;
  sources: string | null;
  created_at: string;
}

const conversationApi = {
  list: () => request<IConversation[]>('/conversations'),
  create: (data: { title: string; knowledge_base_id?: string; knowledge_base_name?: string }) =>
    request<IConversation>('/conversations', { method: 'POST', body: JSON.stringify(data) }),
  get: (id: string) => request<IConversation>(`/conversations/${id}`),
  delete: (id: string) => request<void>(`/conversations/${id}`, { method: 'DELETE' }),
  getMessages: (id: string) => request<IMessage[]>(`/conversations/${id}/messages`),
  addMessage: (id: string, data: { role: string; content: string; sources?: string }) =>
    request<IMessage>(`/conversations/${id}/messages`, { method: 'POST', body: JSON.stringify(data) }),
};

// 默认导出
export default {
  knowledgeBaseApi,
  documentApi,
  chatApi,
  settingsApi,
  conversationApi,
};

// 类型导出
export type KnowledgeBase = IKnowledgeBase;
export type Document = IDocument;
export type ChatSource = IChatSource;
export type ChatResponse = IChatResponse;
export type SystemConfig = ISystemConfig;
export type Conversation = IConversation;
export type Message = IMessage;

// 命名导出
export { knowledgeBaseApi, documentApi, chatApi, settingsApi, conversationApi };

