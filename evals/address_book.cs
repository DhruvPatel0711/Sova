// A tiny made-up app for the Milestone 4 scenarios. Save writes name and phone as one line to the file given as argument.
using System; using System.Drawing; using System.IO; using System.Windows.Forms;
static class Book {
  [STAThread] static void Main(string[] args) {
    var f = new Form { Text = "Address Book", Size = new Size(420, 240), StartPosition = FormStartPosition.CenterScreen };
    var name = new TextBox { Left = 120, Top = 20, Width = 240, AccessibleName = "Name" }; var phone = new TextBox { Left = 120, Top = 60, Width = 240, AccessibleName = "Phone" };
    var save = new Button { Text = "Save", Left = 120, Top = 110 }; var clear = new Button { Text = "Clear", Left = 210, Top = 110 }; var says = new Label { Left = 120, Top = 150, Width = 240 };
    save.Click += (s, e) => { File.AppendAllText(args[0], name.Text + "\t" + phone.Text + "\n"); says.Text = "Saved"; }; clear.Click += (s, e) => { name.Text = phone.Text = ""; };
    f.Controls.AddRange(new Control[] { new Label { Text = "Name", Left = 20, Top = 22 }, name, new Label { Text = "Phone", Left = 20, Top = 62 }, phone, save, clear, says }); Application.Run(f);
  }
}
