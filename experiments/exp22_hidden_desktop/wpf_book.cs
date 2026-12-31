// A tiny made-up WPF program beside evals/address_book.cs, because WPF draws and reports its parts in another way than WinForms.
using System; using System.IO; using System.Windows; using System.Windows.Automation; using System.Windows.Controls;
static class WpfBook {
  [STAThread] static void Main(string[] args) {
    var name = new TextBox(); AutomationProperties.SetName(name, "Name"); var night = new CheckBox { Content = "Night mode" }; var save = new Button { Content = "Save" }; var says = new TextBlock(); var clear = new Button { Content = "Clear" }; var copy = new Button { Content = "Save as" };
    save.Click += (s, e) => { File.AppendAllText(args[0], name.Text + "\t" + night.IsChecked + "\n"); says.Text = "Saved"; };
    clear.Click += (s, e) => { if (MessageBox.Show("Clear everything?", "Really?", MessageBoxButton.YesNo) == MessageBoxResult.Yes) name.Text = ""; };
    copy.Click += (s, e) => { var d = new Microsoft.Win32.SaveFileDialog { Title = "Keep a copy", InitialDirectory = Path.GetDirectoryName(args[0]) }; if (d.ShowDialog() == true) File.WriteAllText(d.FileName, "a copy"); };
    var all = new StackPanel(); foreach (UIElement x in new UIElement[] { name, night, save, clear, copy, says }) all.Children.Add(x);
    new Application().Run(new Window { Title = "Wpf Book", Width = 400, Height = 240, Content = all });
  }
}
