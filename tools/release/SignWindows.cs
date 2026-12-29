// 仅用于用户明确指定 --credential 的 Windows 发版。标准 CLIXML 由当前账户读取。
// 只将凭据通过子进程的 stdin 交给 Android SDK，不经命令行、环境变量或临时明文文件。
using System;
using System.Diagnostics;
using System.IO;
using System.Management.Automation;
using System.Management.Automation.Runspaces;
using System.Text;

static class SignWindows
{
    static PSCredential ReadCredential(string path)
    {
        // CLIXML 需要 Windows PowerShell 的类型表，否则只能得到 PSCustomObject。
        using (var session = RunspaceFactory.CreateRunspace())
        {
            session.Open();
            Runspace.DefaultRunspace = session;
            try
            {
                var value = PSSerializer.Deserialize(File.ReadAllText(path));
                return PSObject.AsPSObject(value).BaseObject as PSCredential;
            }
            finally { Runspace.DefaultRunspace = null; }
        }
    }

    static int Main(string[] args)
    {
        if (args.Length != 6) return 2;
        try
        {
            var credential = ReadCredential(args[3]);
            if (credential == null || credential.Password.Length == 0)
                throw new InvalidDataException();
            using (credential.Password)
            {
                var job = new ProcessStartInfo(args[0],
                    "-jar \"" + args[1] + "\" sign --ks \"" + args[2] +
                    "\" --ks-type PKCS12 --ks-pass stdin --v4-signing-enabled false --out \"" +
                    args[5] + "\" \"" + args[4] + "\"");
                job.UseShellExecute = false;
                job.CreateNoWindow = true;
                job.RedirectStandardInput = true;
                // .NET Framework 使用控制台输入的编码创建管道；不能把 BOM 传给 SDK。
                if (Console.InputEncoding.CodePage == 65001)
                    Console.InputEncoding = new UTF8Encoding(false);
                using (var tool = Process.Start(job))
                {
                    using (var pipe = tool.StandardInput)
                        pipe.WriteLine(credential.GetNetworkCredential().Password);
                    tool.WaitForExit();
                    return tool.ExitCode;
                }
            }
        }
        catch (Exception e)
        {
            Console.Error.WriteLine("Windows 签名失败，请核对当前账户、凭据和 SDK：" + e.GetType().Name);
            return 1;
        }
    }
}
