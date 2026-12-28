#pragma once
#include "chapters.h"

// A separate WebView2 controller keeps third-party pages out of the
// controller's document, even on sites that disallow embedding in frames.
namespace Reader {
static HWND window, address;
static ComPtr<ICoreWebView2Controller> controller;
static ComPtr<ICoreWebView2> page, launcher;
static ComPtr<ICoreWebView2Environment> environment;
static unsigned generation;
static std::wstring next;

static bool https(const std::wstring& url) {
    return url.size() > 8 && url.size() < 8192 && url.compare(0,8,L"https://")==0
        && url.find_first_of(L" \t\r\n\\")==std::wstring::npos;
}
static std::wstring message(ICoreWebView2WebMessageReceivedEventArgs* args) {
    LPWSTR text=nullptr;
    if(FAILED(args->TryGetWebMessageAsString(&text)) || !text) return {};
    std::wstring data(text);
    CoTaskMemFree(text);
    return data;
}
static void layout(HWND h) {
    RECT r={};
    GetClientRect(h,&r);
    const int width=r.right>242 ? r.right-234 : 8;
    MoveWindow(address,102,5,width,30,TRUE);
    MoveWindow(GetDlgItem(h,3),width+108,5,44,30,TRUE);
    MoveWindow(GetDlgItem(h,4),width+158,5,70,30,TRUE);
    r.top=40;
    if(controller && r.bottom>r.top)controller->put_Bounds(r);
}
static LRESULT CALLBACK procedure(HWND h,UINT m,WPARAM w,LPARAM l) {
    switch(m) {
    case WM_CREATE: {
        auto button=[h](int id,int x,LPCWSTR title) {
            CreateWindowW(L"BUTTON",title,WS_VISIBLE|WS_CHILD|WS_TABSTOP,
                x,5,44,30,h,(HMENU)(INT_PTR)id,nullptr,nullptr);
        };
        button(1,4,L"\u2190"); button(2,52,L"\u2192");
        button(3,0,L"Go"); button(4,0,L"Send");
        address=CreateWindowExW(WS_EX_CLIENTEDGE,L"EDIT",L"",
            WS_VISIBLE|WS_CHILD|WS_TABSTOP|ES_AUTOHSCROLL,0,0,0,0,h,nullptr,nullptr,nullptr);
        SendMessageW(address,EM_SETLIMITTEXT,8191,0);
        return 0;
    }
    case WM_SIZE:layout(h);return 0;
    case WM_COMMAND:
        if(!page)return 0;
        switch(LOWORD(w)) {
        case 1:page->GoBack();break;
        case 2:page->GoForward();break;
        case 3:{
            wchar_t buf[8192]={};
            GetWindowTextW(address,buf,8192);
            std::wstring url(buf);
            if(!url.empty() && url.find(L"://")==std::wstring::npos)url=L"https://"+url;
            if(https(url))page->Navigate(url.c_str());
            break;
        }
        case 4:
            page->ExecuteScript(L"chrome.webview.postMessage('MTCHAPTER '+JSON.stringify([location.href]))",nullptr);
            break;
        }
        return 0;
    case WM_DESTROY:
        ++generation;
        if(controller)controller->Close();
        page.Reset();controller.Reset();window=nullptr;address=nullptr;
        return 0;
    }
    return DefWindowProcW(h,m,w,l);
}
static void open(HWND owner,const std::wstring& url) {
    if(!https(url))return;
    next=url;
    if(window) {
        ShowWindow(window,SW_RESTORE);
        SetForegroundWindow(window);
        if(page)page->Navigate(url.c_str());
        return;
    }
    window=CreateWindowW(L"MangaCloudReader",L"Manga Cloud",WS_OVERLAPPEDWINDOW,
        CW_USEDEFAULT,CW_USEDEFAULT,1100,800,owner,nullptr,GetModuleHandleW(nullptr),nullptr);
    if(!window)return;
    ShowWindow(window,SW_SHOW);
    const unsigned id=++generation;
    HRESULT hr=environment->CreateCoreWebView2Controller(window,
        Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>(
        [id](HRESULT result,ICoreWebView2Controller* ctrl)->HRESULT {
            if(id!=generation){if(ctrl)ctrl->Close();return S_OK;}
            if(FAILED(result)||!ctrl){DestroyWindow(window);return E_FAIL;}
            controller=ctrl;layout(window);
            ctrl->get_CoreWebView2(&page);
            EventRegistrationToken t={};
            page->add_NavigationStarting(Callback<ICoreWebView2NavigationStartingEventHandler>(
                [](ICoreWebView2*,ICoreWebView2NavigationStartingEventArgs* args)->HRESULT{
                    LPWSTR raw=nullptr;args->get_Uri(&raw);
                    if(!raw||!https(raw))args->put_Cancel(TRUE);
                    CoTaskMemFree(raw);return S_OK;
                }).Get(),&t);
            page->add_SourceChanged(Callback<ICoreWebView2SourceChangedEventHandler>(
                [](ICoreWebView2* view,ICoreWebView2SourceChangedEventArgs*)->HRESULT{
                    LPWSTR raw=nullptr;view->get_Source(&raw);
                    if(raw&&address)SetWindowTextW(address,raw);
                    CoTaskMemFree(raw);return S_OK;
                }).Get(),&t);
            page->add_NewWindowRequested(Callback<ICoreWebView2NewWindowRequestedEventHandler>(
                [](ICoreWebView2* view,ICoreWebView2NewWindowRequestedEventArgs* args)->HRESULT{
                    args->put_Handled(TRUE);
                    LPWSTR raw=nullptr;args->get_Uri(&raw);
                    BOOL user=FALSE;args->get_IsUserInitiated(&user);
                    if(user&&raw&&https(raw))view->Navigate(raw);
                    CoTaskMemFree(raw);return S_OK;
                }).Get(),&t);
            page->add_WebMessageReceived(Callback<ICoreWebView2WebMessageReceivedEventHandler>(
                [id](ICoreWebView2*,ICoreWebView2WebMessageReceivedEventArgs* args)->HRESULT{
                    auto data=message(args);
                    if(id==generation && data.size()<=300000 && !data.empty()
                            && (data.front()=='[' || data.compare(0,10,L"MTCHAPTER ")==0))
                        launcher->PostWebMessageAsString(data.c_str());
                    return S_OK;
                }).Get(),&t);
            return page->AddScriptToExecuteOnDocumentCreated(MT_CHAPTER_JS,
                Callback<ICoreWebView2AddScriptToExecuteOnDocumentCreatedCompletedHandler>(
                [id](HRESULT,LPCWSTR)->HRESULT{
                    if(id==generation && page)page->Navigate(next.c_str());
                    return S_OK;
                }).Get());
        }).Get());
    if(FAILED(hr))DestroyWindow(window);
}
static void attach(HWND owner,ICoreWebView2* web,const std::wstring& target) {
    launcher=web;
    WNDCLASSW c={}; c.hInstance=GetModuleHandleW(nullptr);c.lpfnWndProc=procedure;
    c.lpszClassName=L"MangaCloudReader";c.hCursor=LoadCursor(nullptr,IDC_ARROW);
    c.hbrBackground=(HBRUSH)(COLOR_WINDOW+1);
    RegisterClassW(&c);
    auto root=target.substr(0,target.find(L'#'));
    EventRegistrationToken t={};
    web->add_WebMessageReceived(Callback<ICoreWebView2WebMessageReceivedEventHandler>(
        [owner,root](ICoreWebView2*,ICoreWebView2WebMessageReceivedEventArgs* args)->HRESULT{
            LPWSTR raw=nullptr;args->get_Source(&raw);
            std::wstring source(raw?raw:L"");CoTaskMemFree(raw);
            if(source.substr(0,source.find(L'#'))!=root)return S_OK;
            auto data=message(args);
            if(data==L"close" && window)PostMessageW(window,WM_CLOSE,0,0);
            else if(data.compare(0,5,L"open ")==0)open(owner,data.substr(5));
            return S_OK;
        }).Get(),&t);
}
}
