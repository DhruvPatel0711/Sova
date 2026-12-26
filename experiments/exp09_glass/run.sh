#!/bin/bash
# Builds and runs Glass.cs with the C# compiler that ships with Windows. Usage: run.sh light|dark BUILD_DIR
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; B="$2"; mkdir -p "$B"
LIB="$(python -c "import webview,os;print(os.path.join(os.path.dirname(webview.__file__),'lib'))" | tr '\\' '/')"
cp "$LIB"/Microsoft.Web.WebView2.*.dll "$LIB/runtimes/win-x64/native/WebView2Loader.dll" "$B/"
F=C:/Windows/Microsoft.NET/Framework64/v4.0.30319; M=C:/Windows/System32/WinMetadata
export MSYS_NO_PATHCONV=1
$F/csc.exe /nologo /platform:x64 /out:"$(cygpath -m "$B")/Glass.exe" /r:$M/Windows.UI.winmd /r:$M/Windows.Foundation.winmd /r:$M/Windows.Graphics.winmd /r:$M/Windows.System.winmd \
  /r:$F/System.Runtime.dll /r:$F/System.Runtime.WindowsRuntime.dll /r:$F/System.Runtime.InteropServices.WindowsRuntime.dll /r:$F/System.Numerics.Vectors.dll /r:$F/System.Numerics.dll /r:$F/System.ObjectModel.dll \
  /r:"$(cygpath -m "$B")/Microsoft.Web.WebView2.Core.dll" /r:"$(cygpath -m "$B")/Microsoft.Web.WebView2.WinForms.dll" "$(cygpath -w "$HERE/Glass.cs")"
timeout 40 "$B/Glass.exe" "$1" "file:///$(cygpath -m "$HERE")/page/desktop-test.html" "$(cygpath -m "$B")/shots"
