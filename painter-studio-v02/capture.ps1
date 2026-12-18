param($name='dark',$dir=$PSScriptRoot)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class NativeWin{
[DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr ctx);
[DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h,IntPtr dc,int flags);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h,out System.Drawing.Rectangle r);
}
"@ -ReferencedAssemblies System.Drawing.Primitives
$timer=[Diagnostics.Stopwatch]::StartNew()
$p=Start-Process "$dir\target\release\nova-painter-studio.exe" -WorkingDirectory $dir -ArgumentList @($dir,"--gallery","--$name") -PassThru
while(!$p.HasExited -and !$p.MainWindowHandle -and $timer.Elapsed.TotalSeconds -lt 10){Start-Sleep -Milliseconds 50;$p.Refresh()}
"$name HWND ms $($timer.ElapsedMilliseconds) exit $($p.ExitCode)"
Start-Sleep -Seconds 5
$p.Refresh()
"Host MiB $($p.WorkingSet64/1MB)"
$h=$p.MainWindowHandle
if($h){
try{
$old=[NativeWin]::SetThreadDpiAwarenessContext([IntPtr](-4))
$r=New-Object Drawing.Rectangle
[NativeWin]::GetWindowRect($h,[ref]$r)
$b=New-Object Drawing.Bitmap ($r.Width-$r.X),($r.Height-$r.Y)
$g=[Drawing.Graphics]::FromImage($b)
$d=$g.GetHdc()
[NativeWin]::PrintWindow($h,$d,2)
$g.ReleaseHdc($d)
$b.Save("$PSScriptRoot\gallery-$name.png")
[NativeWin]::SetThreadDpiAwarenessContext($old)
}finally{$p.CloseMainWindow();$p.WaitForExit(4500)}
}


